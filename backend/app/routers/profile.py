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
    for key, value in updates.items():
        if key == "allergens":
            profile.allergens = normalize_allergens(value)
        elif key == "diet" and value is not None:
            profile.diet = value
        elif key == "city" and value is not None:
            profile.city = value
        elif key == "budget" and value is not None:
            profile.budget = value
        elif key == "address":
            profile.address = value

    db.commit()
    db.refresh(profile)

    return _serialize_profile(user, profile)
