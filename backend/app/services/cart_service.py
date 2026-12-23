from datetime import datetime, timezone

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.config import MAX_ITEM_QUANTITY
from app.database.models import Cart, CartItem, Dish, Restaurant, UserProfile
from app.schemas.user import normalize_allergens
from app.services.geo_service import estimate_eta_minutes
from app.services.safety import (
    check_city_match,
    compute_price_breakdown,
    validate_dish_safety_for_profile,
)


def _get_active_cart(db: Session, user_id: str) -> Cart | None:
    return (
        db.query(Cart)
        .filter(Cart.user_id == user_id, Cart.status == "active")
        .first()
    )


def validate_cart_contents(
    db: Session,
    profile: UserProfile,
    cart: Cart,
) -> tuple[bool, list[str], Restaurant | None, list[dict]]:
    """Revalidate restaurant availability, city match, diet, and allergens.

    Used by view_cart, preview_order, and place_order so profile changes or
    restaurant closures never allow unsafe orders through.
    """
    issues: list[str] = []
    restaurant = db.get(Restaurant, cart.restaurant_id)
    if not restaurant:
        return False, ["Restaurant not found."], None, []

    if not restaurant.is_open:
        issues.append(
            f"{restaurant.name} is currently closed and cannot accept orders."
        )

    city_ok, city_err = check_city_match(profile.city, restaurant.city)
    if not city_ok and city_err:
        issues.append(city_err)

    cart_items = (
        db.query(CartItem)
        .filter(CartItem.cart_id == cart.id)
        .order_by(CartItem.dish_id.asc())
        .all()
    )
    if not cart_items:
        issues.append("Cart is empty.")
        return False, issues, restaurant, []

    detailed_items: list[dict] = []
    for item in cart_items:
        dish = db.get(Dish, item.dish_id)
        if not dish:
            issues.append(f"Dish {item.dish_id} is no longer available.")
            continue

        dish_allergens = normalize_allergens(dish.allergens)
        is_safe, safety_reasons, conflicts = validate_dish_safety_for_profile(
            diet=profile.diet,
            user_allergens=profile.allergens,
            dish_veg_type=dish.veg_type,
            dish_jain_friendly=dish.jain_friendly,
            dish_allergens=dish_allergens,
        )
        if not is_safe:
            for r in safety_reasons:
                issues.append(f"{dish.name} ({dish.id}): {r}")

        if item.quantity < 1 or item.quantity > MAX_ITEM_QUANTITY:
            issues.append(
                f"{dish.name} ({dish.id}): quantity must be between 1 and {MAX_ITEM_QUANTITY}."
            )

        detailed_items.append(
            {
                "dish_id": dish.id,
                "dish_name": dish.name,
                "veg_type": dish.veg_type,
                "jain_friendly": bool(dish.jain_friendly),
                "spice_level": dish.spice_level,
                "allergens": dish_allergens,
                "quantity": item.quantity,
                "unit_price": dish.price,
                "line_total": item.quantity * dish.price,
                "prep_minutes": dish.prep_minutes,
                "is_safe": is_safe,
                "safety_issues": safety_reasons,
                "conflicting_allergens": conflicts,
            }
        )

    return (len(issues) == 0, issues, restaurant, detailed_items)


def _find_safe_alternatives(
    db: Session,
    restaurant_id: str,
    profile: UserProfile,
    limit: int = 3,
) -> list[dict]:
    dishes = (
        db.query(Dish)
        .filter(Dish.restaurant_id == restaurant_id)
        .order_by(Dish.rating.desc(), Dish.price.asc())
        .all()
    )
    alternatives: list[dict] = []
    for dish in dishes:
        is_safe, _, _ = validate_dish_safety_for_profile(
            diet=profile.diet,
            user_allergens=profile.allergens,
            dish_veg_type=dish.veg_type,
            dish_jain_friendly=dish.jain_friendly,
            dish_allergens=dish.allergens,
        )
        if is_safe:
            alternatives.append(
                {
                    "dish_id": dish.id,
                    "name": dish.name,
                    "price": dish.price,
                    "veg_type": dish.veg_type,
                    "jain_friendly": bool(dish.jain_friendly),
                    "allergens": normalize_allergens(dish.allergens),
                }
            )
            if len(alternatives) >= limit:
                break
    return alternatives


def add_to_cart(
    db: Session,
    user_id: str,
    dish_id: str,
    quantity: int = 1,
) -> dict:
    """Add a dish to the authenticated user's active cart with full guardrails."""
    if not isinstance(quantity, int) or isinstance(quantity, bool):
        return {"success": False, "error": "Quantity must be an integer."}

    if quantity < 1 or quantity > MAX_ITEM_QUANTITY:
        return {
            "success": False,
            "error": f"Quantity must be between 1 and {MAX_ITEM_QUANTITY}.",
        }

    profile = db.get(UserProfile, user_id)
    if not profile:
        return {"success": False, "error": "User profile not found."}

    dish = db.query(Dish).filter(Dish.id.ilike(dish_id.strip())).first()
    if not dish:
        return {"success": False, "error": f"Dish '{dish_id}' not found."}

    restaurant = db.get(Restaurant, dish.restaurant_id)
    if not restaurant:
        return {"success": False, "error": "Restaurant not found."}

    if not restaurant.is_open:
        return {
            "success": False,
            "error": f"{restaurant.name} is currently closed and cannot accept orders.",
        }

    # Strict cross-city ordering block
    city_ok, city_err = check_city_match(profile.city, restaurant.city)
    if not city_ok:
        return {"success": False, "error": city_err}

    # Enforce diet + all 7 allergens
    is_safe, safety_reasons, conflicts = validate_dish_safety_for_profile(
        diet=profile.diet,
        user_allergens=profile.allergens,
        dish_veg_type=dish.veg_type,
        dish_jain_friendly=dish.jain_friendly,
        dish_allergens=dish.allergens,
    )
    if not is_safe:
        return {
            "success": False,
            "error": " ".join(safety_reasons),
            "conflicting_allergens": conflicts,
            "safe_alternatives": _find_safe_alternatives(
                db, restaurant.id, profile
            ),
        }

    # Single-restaurant active cart enforcement
    cart = _get_active_cart(db, user_id)
    if cart and cart.restaurant_id != restaurant.id:
        existing_rest = db.get(Restaurant, cart.restaurant_id)
        rest_label = existing_rest.name if existing_rest else cart.restaurant_id
        return {
            "success": False,
            "error": (
                f"Your active cart belongs to {rest_label} ({cart.restaurant_id}). "
                "Please clear or complete it before adding dishes from another restaurant."
            ),
        }

    try:
        if not cart:
            cart = Cart(
                user_id=user_id,
                restaurant_id=restaurant.id,
                status="active",
            )
            db.add(cart)
            db.flush()

        cart_item = (
            db.query(CartItem)
            .filter(CartItem.cart_id == cart.id, CartItem.dish_id == dish.id)
            .first()
        )
        if cart_item:
            if cart_item.quantity + quantity > MAX_ITEM_QUANTITY:
                db.rollback()
                return {
                    "success": False,
                    "error": f"Maximum quantity of {MAX_ITEM_QUANTITY} exceeded for this dish.",
                }
            cart_item.quantity += quantity
            cart_item.unit_price = dish.price
        else:
            cart_item = CartItem(
                cart_id=cart.id,
                dish_id=dish.id,
                quantity=quantity,
                unit_price=dish.price,
            )
            db.add(cart_item)

        cart.updated_at = datetime.now(timezone.utc)
        db.commit()
    except IntegrityError:
        db.rollback()
        return {
            "success": False,
            "error": "Cart update conflicted with a concurrent request. Please retry.",
        }

    cart_view = view_cart(db, user_id)
    return {
        "success": True,
        "message": f"Added {quantity}x {dish.name} to cart.",
        "cart_id": cart.id,
        "restaurant": restaurant.name,
        "restaurant_id": restaurant.id,
        "dish_id": dish.id,
        "dish": dish.name,
        "quantity_added": quantity,
        "total_items": cart_view["total_items"],
        "cart_total": cart_view["subtotal"],
        "estimated_total_with_fees": cart_view["total_amount"],
        "requires_high_value_confirm": cart_view["requires_high_value_confirm"],
    }


def view_cart(db: Session, user_id: str) -> dict:
    """Return the authenticated user's active cart with full safety & price breakdown."""
    profile = db.get(UserProfile, user_id)
    if not profile:
        return {"success": False, "error": "User profile not found."}

    cart = _get_active_cart(db, user_id)
    if not cart:
        breakdown = compute_price_breakdown(0)
        return {
            "success": True,
            "cart_id": None,
            "empty": True,
            "restaurant": None,
            "items": [],
            "total_items": 0,
            "eta_minutes": None,
            "can_checkout": False,
            "validation_issues": [],
            **breakdown,
        }

    valid, issues, restaurant, items = validate_cart_contents(db, profile, cart)
    subtotal = sum(item["line_total"] for item in items)
    total_qty = sum(item["quantity"] for item in items)
    breakdown = compute_price_breakdown(subtotal)

    eta = None
    if restaurant and items:
        max_prep = max(item["prep_minutes"] for item in items)
        eta = estimate_eta_minutes(
            prep_minutes=max_prep,
            restaurant_lat=restaurant.lat,
            restaurant_lng=restaurant.lng,
            city=restaurant.city,
        )

    return {
        "success": True,
        "cart_id": cart.id,
        "empty": len(items) == 0,
        "restaurant": (
            {
                "id": restaurant.id,
                "name": restaurant.name,
                "city": restaurant.city,
                "cuisine": restaurant.cuisine,
                "is_open": bool(restaurant.is_open),
            }
            if restaurant
            else None
        ),
        "items": items,
        "total_items": total_qty,
        "eta_minutes": eta,
        "can_checkout": valid and len(items) > 0,
        "validation_issues": issues,
        **breakdown,
    }


def update_cart_item(
    db: Session,
    user_id: str,
    dish_id: str,
    quantity: int,
) -> dict:
    if not isinstance(quantity, int) or isinstance(quantity, bool):
        return {"success": False, "error": "Quantity must be an integer."}

    if quantity < 0 or quantity > MAX_ITEM_QUANTITY:
        return {
            "success": False,
            "error": f"Quantity must be between 0 and {MAX_ITEM_QUANTITY}.",
        }

    if quantity == 0:
        return remove_cart_item(db, user_id, dish_id)

    profile = db.get(UserProfile, user_id)
    if not profile:
        return {"success": False, "error": "User profile not found."}

    cart = _get_active_cart(db, user_id)
    if not cart:
        return {"success": False, "error": "No active cart found."}

    item = (
        db.query(CartItem)
        .filter(CartItem.cart_id == cart.id, CartItem.dish_id.ilike(dish_id.strip()))
        .first()
    )
    if not item:
        return {"success": False, "error": f"Dish '{dish_id}' is not in your cart."}

    dish = db.get(Dish, item.dish_id)
    restaurant = db.get(Restaurant, cart.restaurant_id)
    if not dish or not restaurant:
        return {"success": False, "error": "Dish or restaurant no longer exists."}

    if not restaurant.is_open:
        return {"success": False, "error": f"{restaurant.name} is currently closed."}

    city_ok, city_err = check_city_match(profile.city, restaurant.city)
    if not city_ok:
        return {"success": False, "error": city_err}

    is_safe, safety_reasons, conflicts = validate_dish_safety_for_profile(
        diet=profile.diet,
        user_allergens=profile.allergens,
        dish_veg_type=dish.veg_type,
        dish_jain_friendly=dish.jain_friendly,
        dish_allergens=dish.allergens,
    )
    if not is_safe:
        return {
            "success": False,
            "error": " ".join(safety_reasons),
            "conflicting_allergens": conflicts,
        }

    item.quantity = quantity
    item.unit_price = dish.price
    cart.updated_at = datetime.now(timezone.utc)
    db.commit()
    return view_cart(db, user_id)


def remove_cart_item(db: Session, user_id: str, dish_id: str) -> dict:
    cart = _get_active_cart(db, user_id)
    if not cart:
        return {"success": False, "error": "No active cart found."}

    item = (
        db.query(CartItem)
        .filter(CartItem.cart_id == cart.id, CartItem.dish_id.ilike(dish_id.strip()))
        .first()
    )
    if not item:
        return {"success": False, "error": f"Dish '{dish_id}' is not in your cart."}

    db.delete(item)
    db.flush()

    remaining = db.query(CartItem).filter(CartItem.cart_id == cart.id).count()
    if remaining == 0:
        cart.status = "cleared"
    cart.updated_at = datetime.now(timezone.utc)
    db.commit()
    return view_cart(db, user_id)


def clear_cart(db: Session, user_id: str) -> dict:
    cart = _get_active_cart(db, user_id)
    if not cart:
        return {
            "success": True,
            "message": "Cart is already empty.",
            **view_cart(db, user_id),
        }

    db.query(CartItem).filter(CartItem.cart_id == cart.id).delete()
    cart.status = "cleared"
    cart.updated_at = datetime.now(timezone.utc)
    db.commit()
    return {
        "success": True,
        "message": "Cart cleared successfully.",
        **view_cart(db, user_id),
    }
