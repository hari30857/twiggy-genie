import uuid
from datetime import datetime, timedelta, timezone

import jwt
from app.config import (
    ACCESS_TOKEN_EXPIRE_MINUTES,
    AUTH_COOKIE_MAX_AGE,
    AUTH_COOKIE_NAME,
    CORS_ORIGINS,
    CSRF_HEADER_NAME,
    CSRF_HEADER_VALUE,
    JWT_ALGORITHM,
    JWT_API_AUDIENCE,
    JWT_ISSUER,
    JWT_SECRET_KEY,
    MCP_RESOURCE_URL,
    MCP_TOKEN_EXPIRE_MINUTES,
)
from app.routers import chat as chat_router
from app.services.auth_service import create_access_token
from tests.conftest import make_eval_token

TRUSTED_ORIGIN = CORS_ORIGINS[0]
CSRF_HEADERS = {
    "Origin": TRUSTED_ORIGIN,
    CSRF_HEADER_NAME: CSRF_HEADER_VALUE,
}


def _signup_and_login(client):
    email = f"cookie-{uuid.uuid4().hex[:8]}@example.com"
    r_signup = client.post(
        "/api/auth/signup",
        json={
            "name": "Cookie User",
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
    return user_id, r_login


def test_login_sets_httponly_cookie_with_expected_attributes(client):
    user_id, r_login = _signup_and_login(client)
    body = r_login.json()
    assert "token" not in body
    assert body["authenticated"] is True
    assert body["user_id"] == user_id

    set_cookie = r_login.headers.get("set-cookie", "")
    lower = set_cookie.lower()
    assert f"{AUTH_COOKIE_NAME}=" in set_cookie
    assert "httponly" in lower
    assert "samesite=lax" in lower
    assert "path=/" in lower
    assert f"max-age={AUTH_COOKIE_MAX_AGE}" in lower
    assert "domain=" not in lower

    # Cookie works for authenticated GET without Authorization header
    r_prof = client.get("/api/profile")
    assert r_prof.status_code == 200
    assert r_prof.json()["user_id"] == user_id

    # Login cookie JWT is REST-only (rejected by /mcp)
    cookie_jwt = r_login.cookies.get(AUTH_COOKIE_NAME)
    payload = jwt.decode(cookie_jwt, options={"verify_signature": False})
    assert payload["iss"] == JWT_ISSUER
    assert payload["aud"] == JWT_API_AUDIENCE
    assert (
        client.post(
            "/mcp",
            headers={
                "Authorization": f"Bearer {cookie_jwt}",
                "Accept": "application/json, text/event-stream",
            },
            json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"},
        ).status_code
        == 401
    )
    client.cookies.clear()


def test_missing_invalid_and_expired_cookies_rejected(client):
    user_id, _ = _signup_and_login(client)
    client.cookies.clear()

    # Missing auth
    assert client.get("/api/profile").status_code == 401

    # Invalid cookie
    client.cookies.set(AUTH_COOKIE_NAME, "not.a.valid.jwt")
    assert client.get("/api/profile").status_code == 401

    # Expired cookie
    now = datetime.now(timezone.utc)
    expired = jwt.encode(
        {
            "sub": str(user_id),
            "iat": int((now - timedelta(hours=2)).timestamp()),
            "exp": int((now - timedelta(hours=1)).timestamp()),
            "jti": str(uuid.uuid4()),
            "iss": JWT_ISSUER,
            "aud": JWT_API_AUDIENCE,
        },
        JWT_SECRET_KEY,
        algorithm=JWT_ALGORITHM,
    )
    client.cookies.set(AUTH_COOKIE_NAME, expired)
    assert client.get("/api/profile").status_code == 401
    client.cookies.clear()


def test_cookie_takes_precedence_over_bearer_when_both_supplied(client):
    user_a, _ = _signup_and_login(client)
    valid_bearer_b = make_eval_token(
        client, diet="nonveg", allergens=[], city="Mumbai", budget=800
    )

    # Cookie for user A + Bearer for user B => authenticated as user A
    r_prof = client.get(
        "/api/profile",
        headers={"Authorization": f"Bearer {valid_bearer_b}"},
    )
    assert r_prof.status_code == 200
    assert r_prof.json()["user_id"] == user_a

    # Invalid cookie + valid Bearer => still fails 401 (no downgrade to Bearer)
    client.cookies.clear()
    client.cookies.set(AUTH_COOKIE_NAME, "invalid.cookie.jwt")
    r_bad = client.get(
        "/api/profile",
        headers={"Authorization": f"Bearer {valid_bearer_b}"},
    )
    assert r_bad.status_code == 401
    client.cookies.clear()


def test_cookie_mutations_enforce_origin_and_custom_csrf_header(client):
    _signup_and_login(client)

    # Missing Origin
    assert (
        client.put(
            "/api/profile",
            headers={CSRF_HEADER_NAME: CSRF_HEADER_VALUE},
            json={"budget": 600},
        ).status_code
        == 403
    )

    # Untrusted Origin (including substring attack)
    for bad_origin in (
        "https://evil.example.com",
        f"{TRUSTED_ORIGIN}.evil.com",
        "*",
    ):
        assert (
            client.put(
                "/api/profile",
                headers={
                    "Origin": bad_origin,
                    CSRF_HEADER_NAME: CSRF_HEADER_VALUE,
                },
                json={"budget": 600},
            ).status_code
            == 403
        )

    # Missing / wrong custom CSRF header
    assert (
        client.put(
            "/api/profile",
            headers={"Origin": TRUSTED_ORIGIN},
            json={"budget": 600},
        ).status_code
        == 403
    )
    assert (
        client.put(
            "/api/profile",
            headers={
                "Origin": TRUSTED_ORIGIN,
                CSRF_HEADER_NAME: "WrongHeaderValue",
            },
            json={"budget": 600},
        ).status_code
        == 403
    )

    # Valid Origin + custom header succeeds
    r_ok = client.put(
        "/api/profile",
        headers=CSRF_HEADERS,
        json={"budget": 650},
    )
    assert r_ok.status_code == 200
    assert r_ok.json()["budget"] == 650

    client.cookies.clear()


def test_bearer_only_requests_do_not_require_csrf_headers(client):
    client.cookies.clear()
    tok = make_eval_token(client, diet="veg", allergens=[], city="Bengaluru", budget=500)

    r_ok = client.put(
        "/api/profile",
        headers={"Authorization": f"Bearer {tok}"},
        json={"budget": 700},
    )
    assert r_ok.status_code == 200
    assert r_ok.json()["budget"] == 700


def test_logout_clears_cookie_and_enforces_csrf(client):
    _signup_and_login(client)

    # Logout without CSRF headers rejected when cookie is present
    assert client.post("/api/auth/logout").status_code == 403

    # Logout with valid CSRF headers clears cookie
    r_out = client.post("/api/auth/logout", headers=CSRF_HEADERS)
    assert r_out.status_code == 200
    assert r_out.json()["authenticated"] is False

    set_cookie = r_out.headers.get("set-cookie", "").lower()
    assert f"{AUTH_COOKIE_NAME}=" in set_cookie
    assert "max-age=0" in set_cookie
    assert "httponly" in set_cookie
    assert "samesite=lax" in set_cookie
    assert "path=/" in set_cookie

    client.cookies.clear()
    assert client.get("/api/profile").status_code == 401


def test_chat_authenticates_with_cookie_and_forwards_short_lived_mcp_only_token(
    client, monkeypatch
):
    user_id, r_login = _signup_and_login(client)
    session_cookie_jwt = r_login.cookies.get(AUTH_COOKIE_NAME)
    captured = {}

    async def fake_run_agent_turn(*, db, user_id, user_token, user_message, session_id):
        captured["user_id"] = user_id
        captured["user_token"] = user_token
        captured["user_message"] = user_message
        return {"reply": "ok", "session_id": "s1", "tool_traces": []}

    monkeypatch.setattr(chat_router, "run_agent_turn", fake_run_agent_turn)

    r_chat = client.post(
        "/api/chat",
        headers=CSRF_HEADERS,
        json={"message": "Find veg biryani"},
    )
    assert r_chat.status_code == 200, r_chat.text
    assert captured["user_id"] == user_id
    forwarded = captured["user_token"]
    assert forwarded != session_cookie_jwt

    payload = jwt.decode(
        forwarded,
        JWT_SECRET_KEY,
        algorithms=[JWT_ALGORITHM],
        issuer=JWT_ISSUER,
        audience=MCP_RESOURCE_URL,
        options={"require": ["sub", "iat", "exp", "iss", "aud"]},
    )
    assert payload["sub"] == user_id
    assert payload["aud"] == MCP_RESOURCE_URL
    ttl = payload["exp"] - payload["iat"]
    assert 120 <= ttl <= 300
    assert ttl == MCP_TOKEN_EXPIRE_MINUTES * 60
    assert ttl < ACCESS_TOKEN_EXPIRE_MINUTES * 60

    # Short-lived MCP-only token is rejected by REST endpoints
    client.cookies.clear()
    assert (
        client.get("/api/profile", headers={"Authorization": f"Bearer {forwarded}"}).status_code
        == 401
    )

    # Short-lived MCP-only token is accepted by /mcp
    assert (
        client.post(
            "/mcp",
            headers={
                "Authorization": f"Bearer {forwarded}",
                "Accept": "application/json, text/event-stream",
            },
            json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"},
        ).status_code
        == 200
    )

    # REST-only token is rejected by /mcp
    rest_only = create_access_token(user_id, audience=JWT_API_AUDIENCE)
    assert (
        client.post(
            "/mcp",
            headers={
                "Authorization": f"Bearer {rest_only}",
                "Accept": "application/json, text/event-stream",
            },
            json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"},
        ).status_code
        == 401
    )


def test_production_rejects_insecure_cookie_configuration(monkeypatch):
    import importlib
    import pytest
    import app.config as config_module

    # Production requires explicit non-localhost origins and defaults AUTH_COOKIE_SECURE to True
    monkeypatch.setenv("ENVIRONMENT", "production")
    monkeypatch.setenv("CORS_ORIGINS", "https://twiggy-genie.vercel.app")
    monkeypatch.setenv("MCP_PUBLIC_URL", "https://twiggy-genie.onrender.com/mcp")
    monkeypatch.setenv("MCP_ISSUER_URL", "https://twiggy-genie.onrender.com")
    monkeypatch.delenv("AUTH_COOKIE_SECURE", raising=False)
    try:
        reloaded = importlib.reload(config_module)
        assert reloaded.IS_PRODUCTION is True
        assert reloaded.AUTH_COOKIE_SECURE is True

        # Explicit AUTH_COOKIE_SECURE=false in production must fail closed
        monkeypatch.setenv("AUTH_COOKIE_SECURE", "false")
        with pytest.raises(ValueError, match="AUTH_COOKIE_SECURE"):
            importlib.reload(config_module)
    finally:
        monkeypatch.undo()
        importlib.reload(config_module)
