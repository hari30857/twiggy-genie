from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.database.connection import get_db
from app.database.models import UserProfile
from app.services.menu_service import get_menu
from app.services.restaurant_service import (
    get_restaurant_details,
    search_restaurants,
)
from app.services.security import get_current_user

router = APIRouter(prefix="/api/restaurants", tags=["Restaurants"])


@router.get("")
def list_restaurants(
    city: str | None = Query(default=None),
    query: str | None = Query(default=None),
    cuisine: str | None = Query(default=None),
    only_open: bool = Query(default=True),
    min_rating: float | None = Query(default=None, ge=0, le=5),
    max_price: int | None = Query(default=None, gt=0),
    diet: str | None = Query(default=None),
    jain_only: bool = Query(default=False),
    exclude_allergens: str | None = Query(
        default=None, description="Comma-separated allergens to exclude"
    ),
    max_spice: int | None = Query(default=None, ge=0, le=5),
    max_eta_minutes: int | None = Query(default=None, gt=0),
    apply_profile_filters: bool = Query(default=True),
    limit: int = Query(default=20, ge=1, le=50),
    user=Depends(get_current_user),
    db: Session = Depends(get_db),
):
    profile = db.get(UserProfile, user.id)
    allergen_list = (
        [a.strip() for a in exclude_allergens.split(",") if a.strip()]
        if exclude_allergens
        else None
    )

    results = search_restaurants(
        db=db,
        city=city,
        query=query,
        cuisine=cuisine,
        only_open=only_open,
        min_rating=min_rating,
        max_price=max_price,
        diet=diet,
        jain_only=jain_only,
        exclude_allergens=allergen_list,
        max_spice=max_spice,
        max_eta_minutes=max_eta_minutes,
        limit=limit,
        user_profile=profile if apply_profile_filters else None,
    )
    return {"count": len(results), "restaurants": results}


@router.get("/{restaurant_id}")
def restaurant_detail(
    restaurant_id: str,
    user=Depends(get_current_user),
    db: Session = Depends(get_db),
):
    profile = db.get(UserProfile, user.id)
    detail = get_restaurant_details(db, restaurant_id, user_profile=profile)
    if not detail:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Restaurant not found",
        )
    return detail


@router.get("/{restaurant_id}/menu")
def restaurant_menu(
    restaurant_id: str,
    query: str | None = Query(default=None),
    dish_id: str | None = Query(default=None),
    diet: str | None = Query(default=None),
    jain_only: bool = Query(default=False),
    exclude_allergens: str | None = Query(
        default=None, description="Comma-separated allergens to exclude"
    ),
    max_price: int | None = Query(default=None, gt=0),
    max_spice: int | None = Query(default=None, ge=0, le=5),
    only_safe: bool = Query(default=False),
    limit: int = Query(default=100, ge=1, le=200),
    user=Depends(get_current_user),
    db: Session = Depends(get_db),
):
    profile = db.get(UserProfile, user.id)
    allergen_list = (
        [a.strip() for a in exclude_allergens.split(",") if a.strip()]
        if exclude_allergens
        else None
    )

    result = get_menu(
        db=db,
        restaurant_id=restaurant_id,
        query=query,
        dish_id=dish_id,
        diet=diet,
        jain_only=jain_only,
        exclude_allergens=allergen_list,
        max_price=max_price,
        max_spice=max_spice,
        only_safe=only_safe,
        limit=limit,
        user_profile=profile,
    )
    if not result.get("success"):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=result.get("error", "Restaurant not found"),
        )
    return result
