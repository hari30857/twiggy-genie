import uuid

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy.orm import Session

from app.config import (
    AUTH_COOKIE_MAX_AGE,
    AUTH_COOKIE_NAME,
    AUTH_COOKIE_SAMESITE,
    AUTH_COOKIE_SECURE,
    JWT_API_AUDIENCE,
)
from app.database.connection import get_db
from app.database.models import User, UserProfile
from app.schemas.auth import LoginRequest, LoginResponse, LogoutResponse
from app.schemas.user import SignupRequest, UserResponse, normalize_allergens
from app.services.auth_service import (
    create_access_token,
    hash_password,
    verify_password,
)
from app.services.rate_limit import rate_limit_by_ip
from app.services.security import verify_cookie_csrf

router = APIRouter(prefix="/api/auth", tags=["Authentication"])


@router.post(
    "/signup",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(rate_limit_by_ip("auth_signup", limit=5, window_seconds=60))],
)
def signup(data: SignupRequest, db: Session = Depends(get_db)):
    email = data.email.lower().strip()
    existing = db.query(User).filter(User.email == email).first()

    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Email already registered",
        )

    user_id = str(uuid.uuid4())

    user = User(
        id=user_id,
        name=data.name,
        email=email,
        password_hash=hash_password(data.password),
    )

    profile = UserProfile(
        user_id=user_id,
        address=data.profile.address,
        address_street=data.profile.address_street,
        address_locality=data.profile.address_locality,
        address_state=data.profile.address_state,
        address_pincode=data.profile.address_pincode,
        address_lat=data.profile.address_lat,
        address_lng=data.profile.address_lng,
        google_place_id=data.profile.google_place_id,
        diet=data.profile.diet,
        allergens=normalize_allergens(data.profile.allergens),
        city=data.profile.city,
        budget=data.profile.budget,
    )

    db.add(user)
    db.add(profile)
    db.commit()
    db.refresh(user)

    return user


@router.post(
    "/login",
    response_model=LoginResponse,
    dependencies=[Depends(rate_limit_by_ip("auth_login", limit=10, window_seconds=60))],
)
def login(data: LoginRequest, response: Response, db: Session = Depends(get_db)):
    email = data.email.lower().strip()
    user = db.query(User).filter(User.email == email).first()

    if not user or not verify_password(data.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
        )

    # Browser session JWT is REST-only; /api/chat mints short-lived MCP-only tokens.
    token = create_access_token(user.id, audience=JWT_API_AUDIENCE)
    response.set_cookie(
        key=AUTH_COOKIE_NAME,
        value=token,
        max_age=AUTH_COOKIE_MAX_AGE,
        path="/",
        httponly=True,
        secure=AUTH_COOKIE_SECURE,
        samesite=AUTH_COOKIE_SAMESITE,
    )

    return LoginResponse(authenticated=True, user_id=user.id)


@router.post(
    "/logout",
    response_model=LogoutResponse,
)
def logout(request: Request, response: Response):
    if request.cookies.get(AUTH_COOKIE_NAME) is not None:
        verify_cookie_csrf(request)

    response.delete_cookie(
        key=AUTH_COOKIE_NAME,
        path="/",
        httponly=True,
        secure=AUTH_COOKIE_SECURE,
        samesite=AUTH_COOKIE_SAMESITE,
    )
    return LogoutResponse(authenticated=False, message="Logged out")
