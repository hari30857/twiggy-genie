
import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database.connection import get_db
from app.database.models import User, UserProfile
from app.schemas.user import SignupRequest, UserResponse
from app.schemas.auth import LoginRequest, TokenResponse
from app.services.auth_service import (
    hash_password,
    verify_password,
    create_access_token
)

router = APIRouter(prefix="/api/auth", tags=["Authentication"])


@router.post("/signup", response_model=UserResponse)
def signup(data: SignupRequest, db: Session = Depends(get_db)):

    existing = db.query(User).filter(
        User.email == data.email.lower()
    ).first()

    if existing:
        raise HTTPException(
            status_code=409,
            detail="Email already registered"
        )

    user_id = str(uuid.uuid4())

    user = User(
        id=user_id,
        name=data.name,
        email=data.email.lower(),
        password_hash=hash_password(data.password)
    )

    profile = UserProfile(
        user_id=user_id,
        address=data.profile.address,
        diet=data.profile.diet,
        allergens=data.profile.allergens,
        city=data.profile.city,
        budget=data.profile.budget
    )

    db.add(user)
    db.add(profile)
    db.commit()
    db.refresh(user)

    return user


@router.post("/login", response_model=TokenResponse)
def login(data: LoginRequest, db: Session = Depends(get_db)):

    user = db.query(User).filter(
        User.email == data.email.lower()
    ).first()

    if not user or not verify_password(
        data.password,
        user.password_hash
    ):
        raise HTTPException(
            status_code=401,
            detail="Invalid email or password"
        )

    token = create_access_token(user.id)

    return {
        "token": token,
        "token_type": "bearer"
    }
