
from mcp.server.mcpserver import Context

from app.services.auth_service import decode_access_token


def get_authenticated_user_id(ctx: Context) -> str:
    """
    Extract and verify the JWT from MCP request headers.
    """

    headers = ctx.headers or {}

    authorization = headers.get("authorization", "")

    if not authorization.startswith("Bearer "):
        raise ValueError("Authentication required. Provide a Bearer token.")

    token = authorization[7:].strip()

    if not token:
        raise ValueError("Bearer token is missing.")

    try:
        payload = decode_access_token(token)
        user_id = payload.get("sub")

        if not user_id:
            raise ValueError("Token does not contain a user ID.")

        return user_id

    except Exception:
        raise ValueError("Invalid or expired authentication token.")
