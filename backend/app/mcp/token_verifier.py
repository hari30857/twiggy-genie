import anyio
from jwt import PyJWTError
from mcp.server.auth.provider import AccessToken, TokenVerifier

from app.config import MCP_RESOURCE_URL
from app.database.connection import SessionLocal
from app.database.models import User
from app.services.auth_service import decode_access_token


def _user_exists(user_id: str) -> bool:
    db = SessionLocal()
    try:
        return db.get(User, user_id) is not None
    finally:
        db.close()


class JWTTokenVerifier(TokenVerifier):
    """Verify per-user Bearer JWTs on the /mcp Streamable HTTP endpoint."""

    async def verify_token(self, token: str) -> AccessToken | None:
        if not token or not token.strip():
            return None

        try:
            payload = decode_access_token(token.strip(), audience=MCP_RESOURCE_URL)
        except PyJWTError:
            return None
        except Exception:
            return None

        user_id = payload.get("sub")
        if not user_id or not isinstance(user_id, str):
            return None

        # Confirm the user still exists in PostgreSQL so stale/revoked users fail closed
        exists = await anyio.to_thread.run_sync(_user_exists, user_id)
        if not exists:
            return None

        expires_at = payload.get("exp")
        return AccessToken(
            token=token.strip(),
            client_id="twiggy-genie-client",
            scopes=["mcp"],
            expires_at=int(expires_at) if expires_at is not None else None,
            resource=MCP_RESOURCE_URL,
            subject=user_id,
            claims=payload,
        )


jwt_token_verifier = JWTTokenVerifier()
