from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.database.connection import get_db
from app.schemas.commerce import (
    CancelOrderRequest,
    PlaceOrderRequest,
    PreviewOrderRequest,
)
from app.services.order_service import (
    cancel_order,
    list_orders,
    place_order,
    preview_order,
    track_order,
)
from app.services.rate_limit import rate_limit_by_user
from app.services.security import get_current_user

router = APIRouter(prefix="/api/orders", tags=["Orders"])


@router.post(
    "/preview",
    dependencies=[Depends(rate_limit_by_user("orders_preview", limit=15, window_seconds=60))],
)
def preview(
    data: PreviewOrderRequest | None = None,
    user=Depends(get_current_user),
    db: Session = Depends(get_db),
):
    address = data.delivery_address if data else None
    result = preview_order(db, user.id, delivery_address=address)
    if not result.get("success"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=result,
        )
    return result


@router.post(
    "",
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(rate_limit_by_user("orders_create", limit=10, window_seconds=60))],
)
def create_order(
    data: PlaceOrderRequest,
    user=Depends(get_current_user),
    db: Session = Depends(get_db),
):
    result = place_order(
        db=db,
        user_id=user.id,
        confirmation_id=data.confirmation_id,
        confirm_high_value=data.confirm_high_value,
    )
    if not result.get("success"):
        code = (
            status.HTTP_409_CONFLICT
            if result.get("requires_high_value_confirm")
            else status.HTTP_400_BAD_REQUEST
        )
        raise HTTPException(status_code=code, detail=result)
    return result


@router.get("")
def get_orders(
    limit: int = Query(default=25, ge=1, le=100),
    user=Depends(get_current_user),
    db: Session = Depends(get_db),
):
    orders = list_orders(db, user.id, limit=limit)
    return {"count": len(orders), "orders": orders}


@router.get("/{order_id}")
def get_order(
    order_id: str,
    user=Depends(get_current_user),
    db: Session = Depends(get_db),
):
    result = track_order(db, user.id, order_id)
    if not result.get("success"):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=result.get("error", "Order not found"),
        )
    return result


@router.post(
    "/{order_id}/cancel",
    dependencies=[Depends(rate_limit_by_user("orders_cancel", limit=10, window_seconds=60))],
)
def cancel(
    order_id: str,
    data: CancelOrderRequest | None = None,
    user=Depends(get_current_user),
    db: Session = Depends(get_db),
):
    reason = data.reason if data else None
    result = cancel_order(db, user.id, order_id, reason=reason)
    if not result.get("success"):
        error_msg = result.get("error", "")
        code = (
            status.HTTP_404_NOT_FOUND
            if "not found" in error_msg.lower()
            else status.HTTP_400_BAD_REQUEST
        )
        raise HTTPException(status_code=code, detail=result)
    return result
