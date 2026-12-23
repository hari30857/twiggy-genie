
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database.connection import get_db
from app.database.models import UserProfile
from app.services.security import get_current_user

router = APIRouter(prefix="/api/profile", tags=["User Profile"])


@router.get("")
def get_profile(
    user=Depends(get_current_user),
    db: Session = Depends(get_db)
):
    profile = db.get(UserProfile, user.id)

    if not profile:
        return {"detail": "Profile not found"}

    return {
        "user_id": user.id,
        "name": user.name,
        "email": user.email,
        "address": profile.address,
        "diet": profile.diet,
        "allergens": profile.allergens,
        "city": profile.city,
        "budget": profile.budget
    }


@router.put("")
def update_profile(
    data: dict,
    user=Depends(get_current_user),
    db: Session = Depends(get_db)
):
    profile = db.get(UserProfile, user.id)

    if not profile:
        return {"detail": "Profile not found"}

    allowed_fields = {
        "address", "diet", "allergens", "city", "budget"
    }

    for key, value in data.items():
        if key in allowed_fields:
            setattr(profile, key, value)

    db.commit()
    db.refresh(profile)

    return {"message": "Profile updated successfully"}
