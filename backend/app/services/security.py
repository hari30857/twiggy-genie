
import secrets

from fastapi import Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.config import (
    AUTH_COOKIE_NAME,
    CORS_ORIGINS,
    CSRF_HEADER_NAME,
    CSRF_HEADER_VALUE,
    JWT_API_AUDIENCE,
)
from app.database.connection import get_db
from app.database.models import User
from app.services.auth_service import decode_access_token

_UNSAFE_METHODS = {"POST", "PUT", "PATCH", "DELETE"}
_ALLOWED_EXACT_ORIGINS = frozenset(origin.strip().rstrip("/") for origin in CORS_ORIGINS)


def _extract_bearer_token(request: Request) -> str | None:
    auth_header = request.headers.get("authorization", "")
    if not auth_header.lower().startswith("bearer "):
        return None
    token = auth_header[7:].strip()
    return token or None


def verify_cookie_csrf(request: Request) -> None:
    """Enforce exact Origin and custom header checks on cookie-authenticated mutations."""
    if request.method.upper() not in _UNSAFE_METHODS:
        return

    origin = request.headers.get("origin", "").strip().rstrip("/")
    if not origin or "*" in origin or origin not in _ALLOWED_EXACT_ORIGINS:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Missing or untrusted Origin header.",
        )

    csrf_value = request.headers.get(CSRF_HEADER_NAME, "").strip()
    if not csrf_value or not secrets.compare_digest(csrf_value, CSRF_HEADER_VALUE):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Missing or invalid {CSRF_HEADER_NAME} header.",
        )


def get_current_user(
    request: Request,
    db: Session = Depends(get_db),
):
    cookie_token = request.cookies.get(AUTH_COOKIE_NAME)
    if cookie_token is not None:
        # Cookie takes precedence over Authorization Bearer when both are present.
        verify_cookie_csrf(request)
        token = cookie_token.strip()
        if not token:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid or expired token",
            )
    else:
        token = _extract_bearer_token(request)
        if not token:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Authentication required",
            )

    try:
        payload = decode_access_token(token, audience=JWT_API_AUDIENCE)
        user_id = payload.get("sub")

        if not user_id or not isinstance(user_id, str):
            raise ValueError("Missing user ID")

    except Exception:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token",
        )

    user = db.get(User, user_id)

    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found",
        )

    return user
