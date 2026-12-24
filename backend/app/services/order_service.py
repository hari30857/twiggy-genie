import secrets
from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from app.config import (
    LIFECYCLE_ACCEPTED_SECONDS,
    LIFECYCLE_DELIVERED_SECONDS,
    LIFECYCLE_OUT_FOR_DELIVERY_SECONDS,
    LIFECYCLE_PREPARING_SECONDS,
    ORDER_CONFIRMATION_TTL_MINUTES,
    ORDER_HIGH_VALUE_THRESHOLD,
)
from app.database.models import (
    Cart,
    Order,
    OrderConfirmation,
    OrderItem,
    Restaurant,
    UserProfile,
)
from app.services.cart_service import validate_cart_contents
from app.services.geo_service import estimate_eta_minutes
from app.services.safety import (
    compute_cart_hash,
    compute_price_breakdown,
    validate_delivery_address,
    validate_profile_delivery_address,
)

ORDER_STAGES = [
    "PLACED",
    "ACCEPTED",
    "PREPARING",
    "OUT_FOR_DELIVERY",
    "DELIVERED",
]

CANCELLABLE_STATUSES = {"PLACED", "ACCEPTED"}


def _ensure_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def compute_lifecycle_status(
    order: Order,
    now: datetime | None = None,
) -> tuple[str, bool, int]:
    """Deterministically compute current order status from elapsed seconds.

    Returns (status, can_cancel, remaining_eta_minutes).
    CANCELLED status is terminal and never overwritten.
    """
    if order.status == "CANCELLED":
        return "CANCELLED", False, 0

    current = _ensure_utc(now or datetime.now(timezone.utc))
    placed = _ensure_utc(order.placed_at)
    elapsed = max(0.0, (current - placed).total_seconds())

    if elapsed >= LIFECYCLE_DELIVERED_SECONDS:
        status = "DELIVERED"
    elif elapsed >= LIFECYCLE_OUT_FOR_DELIVERY_SECONDS:
        status = "OUT_FOR_DELIVERY"
    elif elapsed >= LIFECYCLE_PREPARING_SECONDS:
        status = "PREPARING"
    elif elapsed >= LIFECYCLE_ACCEPTED_SECONDS:
        status = "ACCEPTED"
    else:
        status = "PLACED"

    can_cancel = status in CANCELLABLE_STATUSES
    if status == "DELIVERED":
        remaining = 0
    else:
        remaining = max(1, int(order.eta_minutes - int(elapsed // 60)))

    return status, can_cancel, remaining


def _sync_and_serialize_order(
    db: Session,
    order: Order,
    now: datetime | None = None,
) -> dict:
    computed_status, can_cancel, remaining_eta = compute_lifecycle_status(order, now)
    if order.status != "CANCELLED" and computed_status != order.status:
        order.status = computed_status
        order.updated_at = _ensure_utc(now or datetime.now(timezone.utc))
        db.commit()
        db.refresh(order)

    restaurant = db.get(Restaurant, order.restaurant_id)
    items = (
        db.query(OrderItem)
        .filter(OrderItem.order_id == order.id)
        .order_by(OrderItem.dish_id.asc())
        .all()
    )

    stage_index = (
        ORDER_STAGES.index(order.status) if order.status in ORDER_STAGES else -1
    )
    timeline = [
        {
            "stage": stage,
            "completed": stage_index >= idx and order.status != "CANCELLED",
            "current": order.status == stage,
        }
        for idx, stage in enumerate(ORDER_STAGES)
    ]

    return {
        "order_id": order.id,
        "restaurant": (
            {
                "id": restaurant.id,
                "name": restaurant.name,
                "city": restaurant.city,
                "cuisine": restaurant.cuisine,
            }
            if restaurant
            else {"id": order.restaurant_id, "name": order.restaurant_id}
        ),
        "status": order.status,
        "can_cancel": can_cancel,
        "delivery_address": order.delivery_address,
        "subtotal": order.subtotal,
        "delivery_fee": order.delivery_fee,
        "taxes": order.taxes,
        "total_amount": order.total_amount,
        "eta_minutes": order.eta_minutes,
        "remaining_eta_minutes": remaining_eta,
        "placed_at": _ensure_utc(order.placed_at).isoformat(),
        "updated_at": _ensure_utc(order.updated_at).isoformat(),
        "cancelled_at": (
            _ensure_utc(order.cancelled_at).isoformat() if order.cancelled_at else None
        ),
        "cancel_reason": order.cancel_reason,
        "items": [
            {
                "dish_id": item.dish_id,
                "dish_name": item.dish_name_snapshot,
                "veg_type": item.veg_type_snapshot,
                "quantity": item.quantity,
                "unit_price": item.unit_price,
                "line_total": item.line_total,
            }
            for item in items
        ],
        "timeline": timeline,
    }


def preview_order(
    db: Session,
    user_id: str,
    delivery_address: str | None = None,
) -> dict:
    """Validate cart and issue a single-use, expiring confirmation_id."""
    profile = db.get(UserProfile, user_id)
    if not profile:
        return {"success": False, "error": "User profile not found."}

    cart = (
        db.query(Cart)
        .filter(Cart.user_id == user_id, Cart.status == "active")
        .first()
    )
    if not cart:
        return {"success": False, "error": "Your cart is empty."}

    valid, issues, restaurant, items = validate_cart_contents(db, profile, cart)
    if not valid or restaurant is None:
        return {
            "success": False,
            "error": "Order preview failed safety validation.",
            "validation_issues": issues,
        }

    # Check the authenticated user's saved delivery address completeness before preview.
    # Never fall back to a city-center placeholder or restaurant data.
    profile_addr_ok, saved_address, profile_addr_err = (
        validate_profile_delivery_address(profile)
    )
    if not profile_addr_ok or not saved_address:
        return {
            "success": False,
            "requires_delivery_address": True,
            "error": profile_addr_err,
        }

    if delivery_address is not None:
        arg_ok, cleaned_arg, arg_err = validate_delivery_address(delivery_address)
        if not arg_ok or not cleaned_arg:
            return {
                "success": False,
                "requires_delivery_address": True,
                "error": arg_err,
            }
        effective_address = cleaned_arg
    else:
        effective_address = saved_address

    subtotal = sum(item["line_total"] for item in items)
    breakdown = compute_price_breakdown(subtotal)
    max_prep = max(item["prep_minutes"] for item in items)
    eta = estimate_eta_minutes(
        prep_minutes=max_prep,
        restaurant_lat=restaurant.lat,
        restaurant_lng=restaurant.lng,
        city=restaurant.city,
    )

    snapshot = [
        {
            "dish_id": item["dish_id"],
            "dish_name": item["dish_name"],
            "veg_type": item["veg_type"],
            "quantity": item["quantity"],
            "unit_price": item["unit_price"],
            "line_total": item["line_total"],
        }
        for item in items
    ]
    cart_hash = compute_cart_hash(
        user_id=user_id,
        cart_id=cart.id,
        restaurant_id=restaurant.id,
        delivery_address=effective_address,
        items=snapshot,
    )

    now = datetime.now(timezone.utc)
    expires_at = now + timedelta(minutes=ORDER_CONFIRMATION_TTL_MINUTES)
    confirmation_id = f"cfm_{secrets.token_urlsafe(18)}"

    confirmation = OrderConfirmation(
        id=confirmation_id,
        user_id=user_id,
        cart_id=cart.id,
        restaurant_id=restaurant.id,
        delivery_address=effective_address,
        cart_snapshot=snapshot,
        cart_hash=cart_hash,
        subtotal=breakdown["subtotal"],
        delivery_fee=breakdown["delivery_fee"],
        taxes=breakdown["taxes"],
        total_amount=breakdown["total_amount"],
        eta_minutes=eta,
        requires_high_value_confirm=breakdown["requires_high_value_confirm"],
        high_value_confirmed=False,
        used=False,
        expires_at=expires_at,
    )
    db.add(confirmation)
    db.commit()

    return {
        "success": True,
        "confirmation_id": confirmation_id,
        "expires_at": expires_at.isoformat(),
        "restaurant": {
            "id": restaurant.id,
            "name": restaurant.name,
            "city": restaurant.city,
            "cuisine": restaurant.cuisine,
        },
        "delivery_address": effective_address,
        "items": snapshot,
        "eta_minutes": eta,
        **breakdown,
        "user_budget": profile.budget,
        "exceeds_user_budget": breakdown["total_amount"] > profile.budget,
        "message": (
            f"This order totals ₹{breakdown['total_amount']}, which exceeds the "
            f"₹{ORDER_HIGH_VALUE_THRESHOLD} high-value safety limit. "
            "Two explicit confirmations are required before placing this order."
            if breakdown["requires_high_value_confirm"]
            else f"Please confirm to place this order for ₹{breakdown['total_amount']} "
            f"(ETA ~{eta} mins)."
        ),
    }


def place_order(
    db: Session,
    user_id: str,
    confirmation_id: str,
    confirm_high_value: bool = False,
) -> dict:
    """Atomically validate confirmation and place an order."""
    if not confirmation_id or not confirmation_id.strip():
        return {
            "success": False,
            "error": "A valid confirmation_id from preview_order is required.",
        }

    cid = confirmation_id.strip()
    now = datetime.now(timezone.utc)

    # Lock confirmation row to prevent concurrent double-spend/reuse
    confirmation_query = db.query(OrderConfirmation).filter(
        OrderConfirmation.id == cid
    )
    if db.bind and db.bind.dialect.name == "postgresql":
        confirmation_query = confirmation_query.with_for_update()
    confirmation = confirmation_query.first()

    if not confirmation:
        return {"success": False, "error": "Confirmation ID not found."}

    if confirmation.user_id != user_id:
        return {
            "success": False,
            "error": "This confirmation ID does not belong to the authenticated user.",
        }

    if confirmation.used:
        return {
            "success": False,
            "error": "This confirmation ID has already been used.",
        }

    if _ensure_utc(confirmation.expires_at) < now:
        return {
            "success": False,
            "error": "This confirmation ID has expired. Please run preview_order again.",
        }

    profile = db.get(UserProfile, user_id)
    if not profile:
        return {"success": False, "error": "User profile not found."}

    profile_addr_ok, _, profile_addr_err = validate_profile_delivery_address(
        profile
    )
    if not profile_addr_ok:
        return {
            "success": False,
            "requires_delivery_address": True,
            "error": profile_addr_err,
        }

    conf_addr_ok, confirmed_address, conf_addr_err = validate_delivery_address(
        confirmation.delivery_address
    )
    if not conf_addr_ok or not confirmed_address:
        return {
            "success": False,
            "requires_delivery_address": True,
            "error": conf_addr_err,
        }

    cart_query = db.query(Cart).filter(Cart.id == confirmation.cart_id)
    if db.bind and db.bind.dialect.name == "postgresql":
        cart_query = cart_query.with_for_update()
    cart = cart_query.first()

    if not cart or cart.user_id != user_id or cart.status != "active":
        return {
            "success": False,
            "error": "The associated cart is no longer active. Please run preview_order again.",
        }

    valid, issues, restaurant, current_items = validate_cart_contents(db, profile, cart)
    if not valid or restaurant is None:
        return {
            "success": False,
            "error": "Cart failed safety revalidation at order placement.",
            "validation_issues": issues,
        }

    current_hash = compute_cart_hash(
        user_id=user_id,
        cart_id=cart.id,
        restaurant_id=restaurant.id,
        delivery_address=confirmation.delivery_address,
        items=current_items,
    )
    if current_hash != confirmation.cart_hash:
        return {
            "success": False,
            "error": (
                "Your cart has changed since the preview was generated. "
                "Please call preview_order again to review the updated total."
            ),
        }

    # Recompute authoritative price server-side
    subtotal = sum(item["line_total"] for item in current_items)
    breakdown = compute_price_breakdown(subtotal)

    if breakdown["requires_high_value_confirm"] and not confirm_high_value:
        return {
            "success": False,
            "requires_high_value_confirm": True,
            "error": (
                f"High-value safety gate: total amount ₹{breakdown['total_amount']} "
                f"exceeds ₹{ORDER_HIGH_VALUE_THRESHOLD}. Please obtain a separate "
                "second explicit confirmation and retry with confirm_high_value=true."
            ),
            "confirmation_id": cid,
            "total_amount": breakdown["total_amount"],
        }

    try:
        order = Order(
            user_id=user_id,
            restaurant_id=restaurant.id,
            confirmation_id=confirmation.id,
            status="PLACED",
            delivery_address=confirmation.delivery_address,
            subtotal=breakdown["subtotal"],
            delivery_fee=breakdown["delivery_fee"],
            taxes=breakdown["taxes"],
            total_amount=breakdown["total_amount"],
            eta_minutes=confirmation.eta_minutes,
            placed_at=now,
            updated_at=now,
        )
        db.add(order)
        db.flush()

        for item in current_items:
            db.add(
                OrderItem(
                    order_id=order.id,
                    dish_id=item["dish_id"],
                    dish_name_snapshot=item["dish_name"],
                    veg_type_snapshot=item["veg_type"],
                    quantity=item["quantity"],
                    unit_price=item["unit_price"],
                    line_total=item["line_total"],
                )
            )

        confirmation.used = True
        confirmation.used_at = now
        confirmation.high_value_confirmed = bool(confirm_high_value)
        cart.status = "checked_out"
        cart.updated_at = now

        db.commit()
        db.refresh(order)
    except Exception:
        db.rollback()
        raise

    serialized = _sync_and_serialize_order(db, order, now=now)
    return {
        "success": True,
        "message": "Order placed successfully.",
        **serialized,
    }


def track_order(
    db: Session,
    user_id: str,
    order_id: str,
    now: datetime | None = None,
) -> dict:
    order = (
        db.query(Order)
        .filter(Order.id == order_id.strip(), Order.user_id == user_id)
        .first()
    )
    if not order:
        return {"success": False, "error": "Order not found."}

    return {"success": True, **_sync_and_serialize_order(db, order, now=now)}


def list_orders(
    db: Session,
    user_id: str,
    limit: int = 25,
    now: datetime | None = None,
) -> list[dict]:
    orders = (
        db.query(Order)
        .filter(Order.user_id == user_id)
        .order_by(Order.placed_at.desc())
        .limit(max(1, min(int(limit), 100)))
        .all()
    )
    return [_sync_and_serialize_order(db, order, now=now) for order in orders]


def cancel_order(
    db: Session,
    user_id: str,
    order_id: str,
    reason: str | None = None,
    now: datetime | None = None,
) -> dict:
    order_query = db.query(Order).filter(
        Order.id == order_id.strip(),
        Order.user_id == user_id,
    )
    if db.bind and db.bind.dialect.name == "postgresql":
        order_query = order_query.with_for_update()
    order = order_query.first()

    if not order:
        return {"success": False, "error": "Order not found."}

    if order.status == "CANCELLED":
        return {
            "success": False,
            "error": "This order is already cancelled.",
            "status": "CANCELLED",
        }

    current_time = _ensure_utc(now or datetime.now(timezone.utc))
    current_status, can_cancel, _ = compute_lifecycle_status(order, current_time)

    if not can_cancel:
        return {
            "success": False,
            "error": (
                f"Order cannot be cancelled once it reaches {current_status}. "
                "Cancellation is only allowed during PLACED or ACCEPTED stages."
            ),
            "status": current_status,
        }

    order.status = "CANCELLED"
    order.cancelled_at = current_time
    order.updated_at = current_time
    order.cancel_reason = (reason or "Cancelled by user").strip()[:500]
    db.commit()
    db.refresh(order)

    return {
        "success": True,
        "message": "Order cancelled successfully.",
        **_sync_and_serialize_order(db, order, now=current_time),
    }
