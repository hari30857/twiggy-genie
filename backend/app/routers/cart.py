from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database.connection import get_db
from app.schemas.commerce import AddToCartRequest, UpdateCartItemRequest
from app.services.cart_service import (
    add_to_cart,
    clear_cart,
    remove_cart_item,
    update_cart_item,
    view_cart,
)
from app.services.security import get_current_user

router = APIRouter(prefix="/api/cart", tags=["Cart"])


@router.get("")
def get_cart(
    user=Depends(get_current_user),
    db: Session = Depends(get_db),
):
    result = view_cart(db, user.id)
    if not result.get("success"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=result.get("error", "Could not fetch cart"),
        )
    return result


@router.post("/items")
def add_item(
    data: AddToCartRequest,
    user=Depends(get_current_user),
    db: Session = Depends(get_db),
):
    result = add_to_cart(db, user.id, data.dish_id, data.quantity)
    if not result.get("success"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=result,
        )
    return result


@router.patch("/items/{dish_id}")
def update_item(
    dish_id: str,
    data: UpdateCartItemRequest,
    user=Depends(get_current_user),
    db: Session = Depends(get_db),
):
    result = update_cart_item(db, user.id, dish_id, data.quantity)
    if not result.get("success"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=result,
        )
    return result


@router.delete("/items/{dish_id}")
def delete_item(
    dish_id: str,
    user=Depends(get_current_user),
    db: Session = Depends(get_db),
):
    result = remove_cart_item(db, user.id, dish_id)
    if not result.get("success"):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=result.get("error", "Item not found in cart"),
        )
    return result


@router.delete("")
def empty_cart(
    user=Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return clear_cart(db, user.id)
