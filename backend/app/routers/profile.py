from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database.connection import get_db
from app.database.models import UserProfile
from app.schemas.user import (
    ProfileResponse,
    ProfileUpdateRequest,
    normalize_allergens,
)
from app.services.security import get_current_user

router = APIRouter(prefix="/api/profile", tags=["User Profile"])


def _serialize_profile(user, profile: UserProfile) -> dict:
    return {
        "user_id": user.id,
        "name": user.name,
        "email": user.email,
        "address": profile.address,
        "address_street": profile.address_street,
        "address_locality": profile.address_locality,
        "address_state": profile.address_state,
        "address_pincode": profile.address_pincode,
        "address_lat": profile.address_lat,
        "address_lng": profile.address_lng,
        "google_place_id": profile.google_place_id,
        "diet": profile.diet,
        "allergens": normalize_allergens(profile.allergens),
        "city": profile.city,
        "budget": profile.budget,
    }


@router.get("", response_model=ProfileResponse)
def get_profile(
    user=Depends(get_current_user),
    db: Session = Depends(get_db),
):
    profile = db.get(UserProfile, user.id)

    if not profile:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Profile not found",
        )

    return _serialize_profile(user, profile)


@router.put("", response_model=ProfileResponse)
def update_profile(
    data: ProfileUpdateRequest,
    user=Depends(get_current_user),
    db: Session = Depends(get_db),
):
    profile = db.get(UserProfile, user.id)

    if not profile:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Profile not found",
        )

    updates = data.model_dump(exclude_unset=True)
    address_meta_keys = (
        "address_street",
        "address_locality",
        "address_state",
        "address_pincode",
        "address_lat",
        "address_lng",
        "google_place_id",
    )
    if "address" in updates and not updates["address"]:
        # Clearing the formatted address also clears stale place metadata unless re-supplied.
        for meta_key in address_meta_keys:
            if meta_key not in updates:
                setattr(profile, meta_key, None)

    for key, value in updates.items():
        if key == "allergens":
            profile.allergens = normalize_allergens(value)
        elif key == "diet" and value is not None:
            profile.diet = value
        elif key == "city" and value is not None:
            profile.city = value
        elif key == "budget" and value is not None:
            profile.budget = value
        elif key in ("address", *address_meta_keys):
            setattr(profile, key, value)

    db.commit()
    db.refresh(profile)

    return _serialize_profile(user, profile)
