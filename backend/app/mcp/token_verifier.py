
from mcp.server.auth.provider import TokenVerifier, AccessToken
from app.services.auth_service import decode_access_token


class JWTTokenVerifier(TokenVerifier):

    async def verify_token(self, token: str) -> AccessToken | None:
        try:
            payload = decode_access_token(token)

            user_id = payload.get("sub")
            if not user_id:
                return None

            expires_at = payload.get("exp")

            return AccessToken(
                token=token,
                client_id="twiggy-genie-client",
                scopes=["mcp"],
                expires_at=int(expires_at) if expires_at else None,
                subject=str(user_id),
                claims=payload
            )

        except Exception:
            return None


jwt_token_verifier = JWTTokenVerifier()
