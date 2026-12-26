import uuid
from datetime import datetime, timedelta, timezone

import jwt
import pytest
from mcp.server.auth.middleware.bearer_auth import BearerAuthBackend
from mcp.server.auth.provider import AccessToken
from pydantic import AnyHttpUrl
from starlette.requests import HTTPConnection

from app.config import (
    JWT_ALGORITHM,
    JWT_API_AUDIENCE,
    JWT_ISSUER,
    JWT_SECRET_KEY,
    MCP_RESOURCE_URL,
)
from app.database.models import User
from app.mcp.server import auth_settings
from app.mcp.token_verifier import JWTTokenVerifier
from app.services.auth_service import create_access_token, decode_access_token
from tests.conftest import make_eval_token


def _mint_raw_jwt(payload: dict) -> str:
    return jwt.encode(payload, JWT_SECRET_KEY, algorithm=JWT_ALGORITHM)


def _base_claims(user_id: str) -> dict:
    now = datetime.now(timezone.utc)
    return {
        "sub": str(user_id),
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(minutes=30)).timestamp()),
        "jti": str(uuid.uuid4()),
        "iss": JWT_ISSUER,
        "aud": [JWT_API_AUDIENCE, MCP_RESOURCE_URL],
    }


def _create_user_and_login_token(client) -> tuple[str, str]:
    email = f"jwt-{uuid.uuid4().hex[:8]}@example.com"
    r_signup = client.post(
        "/api/auth/signup",
        json={
            "name": "JWT Tester",
            "email": email,
            "password": "password123",
            "profile": {
                "city": "Bengaluru",
                "address": "Indiranagar",
                "diet": "veg",
                "allergens": [],
                "budget": 500,
            },
        },
    )
    assert r_signup.status_code == 201, r_signup.text
    user_id = r_signup.json()["id"]

    r_login = client.post(
        "/api/auth/login",
        json={"email": email, "password": "password123"},
    )
    assert r_login.status_code == 200, r_login.text
    assert "token" not in r_login.json()
    cookie_token = r_login.cookies.get("twiggy_session")
    assert cookie_token
    client.cookies.clear()
    return user_id, cookie_token


def test_login_and_eval_tokens_contain_iss_and_aud_with_proper_scope(client):
    _, login_tok = _create_user_and_login_token(client)
    eval_tok = make_eval_token(client, diet="veg", allergens=[], city="Bengaluru", budget=500)

    # Browser login JWT is REST-only and rejected by MCP
    login_payload = jwt.decode(login_tok, options={"verify_signature": False})
    assert login_payload["iss"] == JWT_ISSUER
    assert login_payload["aud"] == JWT_API_AUDIENCE
    assert "sub" in login_payload and "iat" in login_payload and "exp" in login_payload and "jti" in login_payload

    assert (
        client.get("/api/profile", headers={"Authorization": f"Bearer {login_tok}"}).status_code
        == 200
    )
    assert (
        client.post(
            "/mcp",
            headers={
                "Authorization": f"Bearer {login_tok}",
                "Accept": "application/json, text/event-stream",
            },
            json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"},
        ).status_code
        == 401
    )

    # Evaluation JWT carries both API and MCP audiences and works on REST and MCP
    eval_payload = jwt.decode(eval_tok, options={"verify_signature": False})
    assert eval_payload["iss"] == JWT_ISSUER
    assert set(eval_payload["aud"]) == {JWT_API_AUDIENCE, MCP_RESOURCE_URL}
    assert "sub" in eval_payload and "iat" in eval_payload and "exp" in eval_payload and "jti" in eval_payload

    assert (
        client.get("/api/profile", headers={"Authorization": f"Bearer {eval_tok}"}).status_code
        == 200
    )
    assert (
        client.post(
            "/mcp",
            headers={
                "Authorization": f"Bearer {eval_tok}",
                "Accept": "application/json, text/event-stream",
            },
            json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"},
        ).status_code
        == 200
    )


def test_mcp_auth_settings_enable_resource_validation():
    assert auth_settings.validate_token_resource is True
    assert str(auth_settings.issuer_url).rstrip("/") == JWT_ISSUER
    assert str(auth_settings.resource_server_url).rstrip("/") == MCP_RESOURCE_URL


def test_missing_or_wrong_issuer_rejected_by_rest_and_mcp(client):
    user_id, _ = _create_user_and_login_token(client)

    missing_iss = _base_claims(user_id)
    missing_iss.pop("iss")
    wrong_iss = _base_claims(user_id)
    wrong_iss["iss"] = "https://untrusted-issuer.example.com"

    for label, payload in (("missing_iss", missing_iss), ("wrong_iss", wrong_iss)):
        tok = _mint_raw_jwt(payload)
        assert (
            client.get("/api/profile", headers={"Authorization": f"Bearer {tok}"}).status_code
            == 401
        ), f"REST accepted {label}"
        assert (
            client.post(
                "/mcp",
                headers={"Authorization": f"Bearer {tok}"},
                json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"},
            ).status_code
            == 401
        ), f"MCP accepted {label}"


def test_missing_or_wrong_audience_rejected(client):
    user_id, _ = _create_user_and_login_token(client)

    missing_aud = _base_claims(user_id)
    missing_aud.pop("aud")
    tok_missing_aud = _mint_raw_jwt(missing_aud)

    # REST rejects missing aud
    assert (
        client.get("/api/profile", headers={"Authorization": f"Bearer {tok_missing_aud}"}).status_code
        == 401
    )
    # MCP rejects missing aud
    assert (
        client.post(
            "/mcp",
            headers={"Authorization": f"Bearer {tok_missing_aud}"},
            json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"},
        ).status_code
        == 401
    )

    # MCP-only token rejected by REST, accepted by MCP
    mcp_only_tok = create_access_token(user_id, audience=MCP_RESOURCE_URL)
    assert (
        client.get("/api/profile", headers={"Authorization": f"Bearer {mcp_only_tok}"}).status_code
        == 401
    )
    assert (
        client.post(
            "/mcp",
            headers={
                "Authorization": f"Bearer {mcp_only_tok}",
                "Accept": "application/json, text/event-stream",
            },
            json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"},
        ).status_code
        == 200
    )

    # REST-only token accepted by REST, rejected by MCP
    rest_only_tok = create_access_token(user_id, audience=JWT_API_AUDIENCE)
    assert (
        client.get("/api/profile", headers={"Authorization": f"Bearer {rest_only_tok}"}).status_code
        == 200
    )
    assert (
        client.post(
            "/mcp",
            headers={"Authorization": f"Bearer {rest_only_tok}"},
            json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"},
        ).status_code
        == 401
    )

    # Completely wrong audience rejected by both
    wrong_aud = _base_claims(user_id)
    wrong_aud["aud"] = ["https://other-service.example.com"]
    tok_wrong_aud = _mint_raw_jwt(wrong_aud)
    assert (
        client.get("/api/profile", headers={"Authorization": f"Bearer {tok_wrong_aud}"}).status_code
        == 401
    )
    assert (
        client.post(
            "/mcp",
            headers={"Authorization": f"Bearer {tok_wrong_aud}"},
            json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"},
        ).status_code
        == 401
    )


def test_expired_jwt_rejected_by_rest_and_mcp(client):
    user_id, _ = _create_user_and_login_token(client)
    now = datetime.now(timezone.utc)
    expired = {
        "sub": str(user_id),
        "iat": int((now - timedelta(hours=2)).timestamp()),
        "exp": int((now - timedelta(hours=1)).timestamp()),
        "jti": str(uuid.uuid4()),
        "iss": JWT_ISSUER,
        "aud": [JWT_API_AUDIENCE, MCP_RESOURCE_URL],
    }
    tok = _mint_raw_jwt(expired)

    assert (
        client.get("/api/profile", headers={"Authorization": f"Bearer {tok}"}).status_code
        == 401
    )
    assert (
        client.post(
            "/mcp",
            headers={"Authorization": f"Bearer {tok}"},
            json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"},
        ).status_code
        == 401
    )


@pytest.mark.anyio
async def test_mcp_bearer_auth_rejects_mismatched_resource(client, db):
    user_id, login_tok = _create_user_and_login_token(client)
    assert db.get(User, user_id) is not None

    # REST-only login token is rejected by JWTTokenVerifier
    verifier = JWTTokenVerifier()
    assert await verifier.verify_token(login_tok) is None

    # MCP-scoped token passes verifier and populates resource matching MCP_RESOURCE_URL
    mcp_tok = create_access_token(user_id, audience=MCP_RESOURCE_URL)
    access_token = await verifier.verify_token(mcp_tok)
    assert access_token is not None
    assert access_token.resource == MCP_RESOURCE_URL

    # BearerAuthBackend rejects a token whose AccessToken.resource differs from resource_server_url
    class _WrongResourceVerifier:
        async def verify_token(self, token: str):
            return AccessToken(
                token=token,
                client_id="twiggy-genie-client",
                scopes=["mcp"],
                resource="https://wrong-resource.example.com/mcp",
                subject=user_id,
            )

    backend = BearerAuthBackend(
        _WrongResourceVerifier(),
        resource_server_url=AnyHttpUrl(MCP_RESOURCE_URL),
    )
    scope = {
        "type": "http",
        "headers": [(b"authorization", f"Bearer {mcp_tok}".encode())],
    }
    conn = HTTPConnection(scope)
    assert await backend.authenticate(conn) is None


def test_decode_access_token_requires_standard_claims():
    now = datetime.now(timezone.utc)
    missing_iat = {
        "sub": "user-1",
        "exp": int((now + timedelta(minutes=10)).timestamp()),
        "iss": JWT_ISSUER,
        "aud": [JWT_API_AUDIENCE, MCP_RESOURCE_URL],
    }
    with pytest.raises(jwt.MissingRequiredClaimError):
        decode_access_token(_mint_raw_jwt(missing_iat), audience=JWT_API_AUDIENCE)
