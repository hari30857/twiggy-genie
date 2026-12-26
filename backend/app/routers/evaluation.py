import os
import secrets
import uuid

from fastapi import APIRouter, Depends, Header, HTTPException, status
from pydantic import BaseModel, Field, field_validator
from sqlalchemy.orm import Session

from app.database.connection import get_db
from app.database.models import User, UserProfile
from app.schemas.user import DietType, normalize_allergens
from app.services.auth_service import create_access_token, hash_password
from app.services.rate_limit import rate_limit_by_ip

router = APIRouter(prefix="/api/eval", tags=["Evaluation"])


class EvalProfile(BaseModel):
    diet: DietType
    allergens: list[str] = Field(default_factory=list)
    city: str = Field(min_length=1, max_length=100)
    budget: int = Field(default=500, gt=0, le=100000)
    address: str | None = Field(default=None, max_length=500)
    address_street: str | None = Field(default=None, max_length=255)
    address_locality: str | None = Field(default=None, max_length=255)
    address_state: str | None = Field(default=None, max_length=100)
    address_pincode: str | None = Field(default=None, max_length=20)
    address_lat: float | None = Field(default=None, ge=-90, le=90)
    address_lng: float | None = Field(default=None, ge=-180, le=180)
    google_place_id: str | None = Field(default=None, max_length=255)

    @field_validator("city")
    @classmethod
    def strip_city(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("City cannot be empty.")
        return cleaned

    @field_validator("allergens")
    @classmethod
    def clean_allergens(cls, value: list[str]) -> list[str]:
        return normalize_allergens(value)


def _verify_eval_access(
    x_eval_key: str | None = Header(default=None, alias="X-Eval-Key"),
) -> None:
    """Require explicit opt-in flag and matching X-Eval-Key header (fail closed)."""
    enabled = os.getenv("ENABLE_EVAL_ENDPOINT", "false").strip().lower() in (
        "1",
        "true",
        "yes",
    )
    if not enabled:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Evaluation endpoint is disabled.",
        )

    expected_key = os.getenv("EVAL_API_KEY", "").strip()
    if not expected_key:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Evaluation endpoint is not configured.",
        )

    provided_key = (x_eval_key or "").strip()
    if not provided_key or not secrets.compare_digest(provided_key, expected_key):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Invalid or missing evaluation API key.",
        )


@router.post(
    "/token",
    dependencies=[
        Depends(rate_limit_by_ip("eval_token", limit=60, window_seconds=60)),
        Depends(_verify_eval_access),
    ],
)
def create_eval_token(
    profile: EvalProfile,
    db: Session = Depends(get_db),
):
    user_id = str(uuid.uuid4())

    user = User(
        id=user_id,
        name="Evaluation User",
        email=f"eval-{user_id}@twiggy.local",
        password_hash=hash_password(uuid.uuid4().hex),
    )

    user_profile = UserProfile(
        user_id=user_id,
        diet=profile.diet,
        allergens=normalize_allergens(profile.allergens),
        city=profile.city,
        budget=profile.budget,
        address=profile.address,
        address_street=profile.address_street,
        address_locality=profile.address_locality,
        address_state=profile.address_state,
        address_pincode=profile.address_pincode,
        address_lat=profile.address_lat,
        address_lng=profile.address_lng,
        google_place_id=profile.google_place_id,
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
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Could not create evaluation user",
        )
