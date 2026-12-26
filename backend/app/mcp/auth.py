from jwt import PyJWTError
from mcp.server.auth.middleware.auth_context import get_access_token
from mcp.server.mcpserver import Context

from app.config import MCP_RESOURCE_URL
from app.services.auth_service import decode_access_token


def get_authenticated_user_id(ctx: Context | None) -> str:
    """Resolve authenticated user_id exclusively from a verified Bearer JWT.

    Checks the MCP SDK auth context populated by RequireAuthMiddleware first,
    then falls back to verifying the Authorization header directly (for direct
    unit invocations). Never trusts any LLM-supplied user_id argument.
    """
    access_token = get_access_token()
    if access_token is not None and access_token.subject:
        return str(access_token.subject)

    if ctx is None:
        raise ValueError("Authentication required. Missing request context.")

    headers = ctx.headers or {}
    authorization = ""
    for key, value in headers.items():
        if key.lower() == "authorization":
            authorization = value
            break

    if not authorization.startswith("Bearer "):
        raise ValueError("Authentication required. Provide a Bearer token.")

    token = authorization[7:].strip()
    if not token:
        raise ValueError("Bearer token is missing.")

    try:
        payload = decode_access_token(token, audience=MCP_RESOURCE_URL)
    except PyJWTError as exc:
        raise ValueError("Invalid or expired authentication token.") from exc

    user_id = payload.get("sub")
    if not user_id:
        raise ValueError("Token does not contain a valid user ID.")

    return str(user_id)
