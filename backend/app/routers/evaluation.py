
import uuid

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from pydantic import BaseModel, Field
from typing import Literal

from app.database.connection import get_db
from app.database.models import User, UserProfile
from app.services.auth_service import (
    hash_password,
    create_access_token
)

router = APIRouter(prefix="/api/eval", tags=["Evaluation"])


class EvalProfile(BaseModel):
    diet: Literal["veg", "jain", "eggetarian", "nonveg"]
    allergens: list[str] = Field(default_factory=list)
    city: str
    budget: int = Field(default=500, gt=0)


@router.post("/token")
def create_eval_token(
    profile: EvalProfile,
    db: Session = Depends(get_db)
):
    user_id = str(uuid.uuid4())

    user = User(
        id=user_id,
        name="Evaluation User",
        email=f"eval-{user_id}@twiggy.local",
        password_hash=hash_password(uuid.uuid4().hex)
    )

    user_profile = UserProfile(
        user_id=user_id,
        diet=profile.diet,
        allergens=profile.allergens,
        city=profile.city,
        budget=profile.budget,
        address=None
    )

    try:
        db.add(user)
        db.add(user_profile)
        db.commit()

        token = create_access_token(user_id)

        return {"token": token}

    except Exception:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Could not create evaluation user"
        )
