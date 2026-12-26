import importlib
import uuid

import httpx
import pytest
from openai import APIConnectionError, APIError, RateLimitError

import app.config as config_module
from app.mcp.server import build_transport_security
from app.routers import chat as chat_router
from tests.conftest import make_eval_token


def _auth_header(client):
    tok = make_eval_token(client, diet="veg", allergens=[], city="Bengaluru", budget=500)
    return {"Authorization": f"Bearer {tok}"}


@pytest.mark.parametrize(
    "exc,expected_status",
    [
        (
            APIConnectionError(
                message="secret internal host http://10.0.0.5:11434",
                request=httpx.Request("POST", "http://10.0.0.5:11434/v1/chat/completions"),
            ),
            503,
        ),
        (
            RateLimitError(
                message="sk-secret-key quota exceeded",
                response=httpx.Response(
                    429,
                    request=httpx.Request("POST", "https://api.openai.com/v1/chat/completions"),
                ),
                body={"error": {"message": "sk-secret-key quota exceeded"}},
            ),
            429,
        ),
        (
            APIError(
                message="upstream trace internal-detail-xyz",
                request=httpx.Request("POST", "https://api.openai.com/v1/chat/completions"),
                body=None,
            ),
            502,
        ),
        (RuntimeError("raw runtime secret-path=/etc/shadow"), 503),
        (ValueError("raw internal value-error-token"), 400),
    ],
)
def test_chat_sanitizes_provider_and_runtime_errors(client, monkeypatch, exc, expected_status):
    headers = _auth_header(client)

    async def _fail_turn(**_kwargs):
        raise exc

    monkeypatch.setattr(chat_router, "run_agent_turn", _fail_turn)

    resp = client.post("/api/chat", headers=headers, json={"message": "Hello"})
    assert resp.status_code == expected_status
    body = resp.text.lower()
    for leaked in (
        "10.0.0.5",
        "sk-secret-key",
        "internal-detail-xyz",
        "/etc/shadow",
        "value-error-token",
        "ollama serve",
    ):
        assert leaked not in body


def test_production_rejects_missing_or_localhost_defaults(monkeypatch):
    def _set_valid_prod():
        monkeypatch.setenv("ENVIRONMENT", "production")
        monkeypatch.setenv("CORS_ORIGINS", "https://twiggy-genie.vercel.app")
        monkeypatch.setenv("MCP_PUBLIC_URL", "https://twiggy-genie.onrender.com/mcp")
        monkeypatch.setenv("MCP_ISSUER_URL", "https://twiggy-genie.onrender.com")
        monkeypatch.setenv("AUTH_COOKIE_SECURE", "true")

    try:
        # Missing CORS_ORIGINS
        _set_valid_prod()
        monkeypatch.delenv("CORS_ORIGINS", raising=False)
        with pytest.raises(ValueError, match="CORS_ORIGINS"):
            importlib.reload(config_module)

        # Localhost CORS_ORIGINS
        _set_valid_prod()
        monkeypatch.setenv("CORS_ORIGINS", "http://localhost:3000")
        with pytest.raises(ValueError, match="localhost"):
            importlib.reload(config_module)

        # Missing MCP_PUBLIC_URL
        _set_valid_prod()
        monkeypatch.delenv("MCP_PUBLIC_URL", raising=False)
        with pytest.raises(ValueError, match="MCP_PUBLIC_URL"):
            importlib.reload(config_module)

        # Localhost MCP_PUBLIC_URL
        _set_valid_prod()
        monkeypatch.setenv("MCP_PUBLIC_URL", "http://127.0.0.1:8000/mcp")
        with pytest.raises(ValueError, match="localhost"):
            importlib.reload(config_module)

        # Missing MCP_ISSUER_URL
        _set_valid_prod()
        monkeypatch.delenv("MCP_ISSUER_URL", raising=False)
        with pytest.raises(ValueError, match="MCP_ISSUER_URL"):
            importlib.reload(config_module)

        # Localhost MCP_ISSUER_URL
        _set_valid_prod()
        monkeypatch.setenv("MCP_ISSUER_URL", "http://localhost:8000")
        with pytest.raises(ValueError, match="localhost"):
            importlib.reload(config_module)

        # Valid production config succeeds
        _set_valid_prod()
        reloaded = importlib.reload(config_module)
        assert reloaded.IS_PRODUCTION is True
        assert reloaded.CORS_ORIGINS == ["https://twiggy-genie.vercel.app"]
        assert reloaded.MCP_RESOURCE_URL == "https://twiggy-genie.onrender.com/mcp"
    finally:
        monkeypatch.undo()
        importlib.reload(config_module)


def test_mcp_transport_security_excludes_localhost_in_production():
    prod_sec = build_transport_security(
        is_production=True,
        mcp_resource_url="https://twiggy-genie-2tfx.onrender.com/mcp",
        allowed_hosts_raw="localhost:8000,127.0.0.1:8000,custom.example.com,*",
        allowed_origins_raw="http://localhost:3000,http://127.0.0.1:3000,https://custom.example.com,*",
    )
    assert prod_sec.allowed_hosts == [
        "twiggy-genie-2tfx.onrender.com",
        "custom.example.com",
    ]
    assert prod_sec.allowed_origins == [
        "https://twiggy-genie-2tfx.onrender.com",
        "https://custom.example.com",
    ]
    assert all("localhost" not in h and "127.0.0.1" not in h for h in prod_sec.allowed_hosts)
    assert all("localhost" not in o and "127.0.0.1" not in o for o in prod_sec.allowed_origins)


def test_signup_rejects_out_of_range_optional_coordinates(client):
    r = client.post(
        "/api/auth/signup",
        json={
            "name": "Bad Coords",
            "email": f"bad-coords-{uuid.uuid4().hex[:8]}@example.com",
            "password": "password123",
            "profile": {
                "city": "Bengaluru",
                "address_lat": 95.0,
                "address_lng": 77.59,
                "diet": "veg",
                "allergens": [],
                "budget": 500,
            },
        },
    )
    assert r.status_code == 422


def test_frontend_browser_code_uses_same_origin_proxy_only():
    from pathlib import Path

    repo_root = Path(__file__).resolve().parents[2]
    frontend_dir = repo_root / "frontend"

    api_client = (frontend_dir / "lib" / "api.ts").read_text(encoding="utf-8")
    assert 'const API_BASE = "/api/proxy";' in api_client
    assert "NEXT_PUBLIC_API_BASE_URL" not in api_client
    assert "onrender.com" not in api_client
    assert 'credentials: "include"' in api_client

    proxy_route = (
        frontend_dir / "app" / "api" / "proxy" / "[...path]" / "route.ts"
    ).read_text(encoding="utf-8")
    assert "process.env.API_ORIGIN" in proxy_route
    assert "NEXT_PUBLIC_API_ORIGIN" not in proxy_route
    assert "NEXT_PUBLIC_API_BASE_URL" not in proxy_route

    for subdir in ("app", "components", "lib"):
        for file_path in (frontend_dir / subdir).rglob("*"):
            if not file_path.is_file() or file_path.suffix not in (".ts", ".tsx", ".js", ".jsx"):
                continue
            content = file_path.read_text(encoding="utf-8")
            assert "onrender.com" not in content, f"Direct Render URL found in {file_path}"
            assert "NEXT_PUBLIC_API_BASE_URL" not in content, (
                f"NEXT_PUBLIC_API_BASE_URL found in {file_path}"
            )

