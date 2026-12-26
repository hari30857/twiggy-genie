import pytest

from app.config import parse_cors_origins


def test_parse_cors_origins_normalizes_and_rejects_wildcards():
    assert parse_cors_origins(" https://example.com/ , *, http://localhost:3000/ , https://example.com ") == [
        "https://example.com",
        "http://localhost:3000",
    ]
    assert parse_cors_origins("https://*.example.com, http://127.0.0.1:3000") == [
        "http://127.0.0.1:3000"
    ]

    with pytest.raises(ValueError, match="non-wildcard"):
        parse_cors_origins("*")

    with pytest.raises(ValueError, match="non-wildcard"):
        parse_cors_origins("  ,  , ")


def test_cors_allows_configured_origin_and_exposes_retry_after(client):
    resp = client.get("/health", headers={"Origin": "http://localhost:3000"})
    assert resp.status_code == 200
    assert resp.headers.get("access-control-allow-origin") == "http://localhost:3000"
    assert resp.headers.get("access-control-allow-credentials") != "true"
    exposed = (resp.headers.get("access-control-expose-headers") or "").lower()
    assert "retry-after" in exposed


@pytest.mark.parametrize("method", ["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"])
def test_cors_preflight_allows_explicit_methods_and_headers(client, method):
    resp = client.options(
        "/api/profile",
        headers={
            "Origin": "http://localhost:3000",
            "Access-Control-Request-Method": method,
            "Access-Control-Request-Headers": "Authorization, Content-Type",
        },
    )
    assert resp.status_code == 200
    assert resp.headers.get("access-control-allow-origin") == "http://localhost:3000"
    assert resp.headers.get("access-control-allow-credentials") != "true"
    allowed_methods = (resp.headers.get("access-control-allow-methods") or "").upper()
    assert method in allowed_methods
    allowed_headers = (resp.headers.get("access-control-allow-headers") or "").lower()
    assert "authorization" in allowed_headers
    assert "content-type" in allowed_headers


def test_cors_rejects_untrusted_origin(client):
    resp = client.get("/health", headers={"Origin": "https://evil.example.com"})
    assert "access-control-allow-origin" not in resp.headers

    preflight = client.options(
        "/api/profile",
        headers={
            "Origin": "https://evil.example.com",
            "Access-Control-Request-Method": "GET",
        },
    )
    assert preflight.status_code == 400
    assert "access-control-allow-origin" not in preflight.headers


def test_cors_preflight_rejects_disallowed_method_and_header(client):
    bad_method = client.options(
        "/api/profile",
        headers={
            "Origin": "http://localhost:3000",
            "Access-Control-Request-Method": "TRACE",
        },
    )
    assert bad_method.status_code == 400

    bad_header = client.options(
        "/api/profile",
        headers={
            "Origin": "http://localhost:3000",
            "Access-Control-Request-Method": "GET",
            "Access-Control-Request-Headers": "X-Evil-Header",
        },
    )
    assert bad_header.status_code == 400
