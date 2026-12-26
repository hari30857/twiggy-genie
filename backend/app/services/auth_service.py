import uuid
from datetime import datetime, timedelta, timezone

import jwt
from pwdlib import PasswordHash

from app.config import (
    ACCESS_TOKEN_EXPIRE_MINUTES,
    JWT_ALGORITHM,
    JWT_API_AUDIENCE,
    JWT_ISSUER,
    JWT_SECRET_KEY,
    MCP_RESOURCE_URL,
    MCP_TOKEN_EXPIRE_MINUTES,
)

password_hash = PasswordHash.recommended()


def hash_password(password: str) -> str:
    return password_hash.hash(password)


def verify_password(password: str, hashed: str) -> bool:
    return password_hash.verify(password, hashed)


def create_access_token(
    user_id: str,
    *,
    audience: str | list[str] | None = None,
    expires_minutes: int | None = None,
) -> str:
    now = datetime.now(timezone.utc)
    ttl_minutes = (
        expires_minutes if expires_minutes is not None else ACCESS_TOKEN_EXPIRE_MINUTES
    )
    expires = now + timedelta(minutes=ttl_minutes)

    aud = audience if audience is not None else [JWT_API_AUDIENCE, MCP_RESOURCE_URL]

    payload = {
        "sub": str(user_id),
        "iat": int(now.timestamp()),
        "exp": int(expires.timestamp()),
        "jti": str(uuid.uuid4()),
        "iss": JWT_ISSUER,
        "aud": aud,
    }

    return jwt.encode(
        payload,
        JWT_SECRET_KEY,
        algorithm=JWT_ALGORITHM,
    )


def create_mcp_access_token(user_id: str) -> str:
    """Mint a short-lived (2-5 min) MCP-only JWT for internal /api/chat -> /mcp calls."""
    return create_access_token(
        user_id,
        audience=MCP_RESOURCE_URL,
        expires_minutes=MCP_TOKEN_EXPIRE_MINUTES,
    )


def decode_access_token(
    token: str,
    *,
    audience: str | None = None,
) -> dict:
    expected_audience = audience if audience is not None else JWT_API_AUDIENCE
    return jwt.decode(
        token,
        JWT_SECRET_KEY,
        algorithms=[JWT_ALGORITHM],
        issuer=JWT_ISSUER,
        audience=expected_audience,
        options={"require": ["sub", "iat", "exp", "iss", "aud"]},
    )
