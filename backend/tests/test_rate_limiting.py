import os
from types import SimpleNamespace
import uuid

from app.services.rate_limit import SlidingWindowRateLimiter, get_client_ip
from tests.conftest import make_eval_token


def _fake_request(client_host: str = "198.51.100.10", x_forwarded_for: str | None = None):
    headers = {}
    if x_forwarded_for is not None:
        headers["x-forwarded-for"] = x_forwarded_for
    return SimpleNamespace(
        client=SimpleNamespace(host=client_host),
        headers=headers,
    )


def test_login_rate_limit_returns_429_with_retry_after(client):
    payload = {"email": "nobody@example.com", "password": "wrong-password"}
    for _ in range(10):
        resp = client.post("/api/auth/login", json=payload)
        assert resp.status_code == 401

    blocked = client.post("/api/auth/login", json=payload)
    assert blocked.status_code == 429
    assert int(blocked.headers["Retry-After"]) >= 1
    assert "too many requests" in blocked.json()["detail"].lower()


def test_signup_rate_limit_returns_429(client):
    for i in range(5):
        email = f"rl-signup-{i}-{uuid.uuid4().hex[:6]}@example.com"
        resp = client.post(
            "/api/auth/signup",
            json={
                "name": "Rate Limit User",
                "email": email,
                "password": "password123",
                "profile": {
                    "city": "Bengaluru",
                    "diet": "veg",
                    "allergens": [],
                    "budget": 500,
                },
            },
        )
        assert resp.status_code == 201

    blocked = client.post(
        "/api/auth/signup",
        json={
            "name": "Rate Limit User 6",
            "email": f"rl-signup-6-{uuid.uuid4().hex[:6]}@example.com",
            "password": "password123",
            "profile": {
                "city": "Bengaluru",
                "diet": "veg",
                "allergens": [],
                "budget": 500,
            },
        },
    )
    assert blocked.status_code == 429
    assert int(blocked.headers["Retry-After"]) >= 1


def test_eval_token_allows_40_intent_burst_and_caps_above_60(client):
    headers = {"X-Eval-Key": os.environ["EVAL_API_KEY"]}
    payload = {"diet": "veg", "allergens": [], "city": "Bengaluru", "budget": 500}

    for _ in range(60):
        resp = client.post("/api/eval/token", json=payload, headers=headers)
        assert resp.status_code == 200

    blocked = client.post("/api/eval/token", json=payload, headers=headers)
    assert blocked.status_code == 429
    assert int(blocked.headers["Retry-After"]) >= 1


def test_order_preview_rate_limit_isolated_per_user(client):
    tok_a = make_eval_token(client, diet="veg", city="Bengaluru", budget=500)
    tok_b = make_eval_token(client, diet="veg", city="Bengaluru", budget=500)
    h_a = {"Authorization": f"Bearer {tok_a}"}
    h_b = {"Authorization": f"Bearer {tok_b}"}

    # User A hits the 15/min limit (empty cart returns 400 before throttling)
    for _ in range(15):
        resp = client.post("/api/orders/preview", headers=h_a, json={})
        assert resp.status_code == 400

    blocked_a = client.post("/api/orders/preview", headers=h_a, json={})
    assert blocked_a.status_code == 429
    assert int(blocked_a.headers["Retry-After"]) >= 1

    # User B is completely unaffected
    resp_b = client.post("/api/orders/preview", headers=h_b, json={})
    assert resp_b.status_code == 400


def test_health_and_root_are_exempt_from_rate_limiting(client):
    for _ in range(100):
        assert client.get("/health").status_code == 200
        assert client.get("/").status_code == 200


def test_trusted_proxy_ip_prevents_leftmost_spoofing(monkeypatch):
    # Without TRUST_PROXY_HEADERS, ignore X-Forwarded-For completely
    monkeypatch.setenv("TRUST_PROXY_HEADERS", "false")
    req = _fake_request("10.0.0.1", x_forwarded_for="1.2.3.4, 203.0.113.55")
    assert get_client_ip(req) == "10.0.0.1"

    # With TRUST_PROXY_HEADERS=true and count=1, pick rightmost IP (ignore spoofed 1.2.3.4)
    monkeypatch.setenv("TRUST_PROXY_HEADERS", "true")
    monkeypatch.setenv("TRUSTED_PROXY_COUNT", "1")
    assert get_client_ip(req) == "203.0.113.55"

    # Invalid IP falls back cleanly to request.client.host
    bad_req = _fake_request("10.0.0.1", x_forwarded_for="1.2.3.4, not-an-ip")
    assert get_client_ip(bad_req) == "10.0.0.1"

    # Spoofed leftmost X-Forwarded-For cannot bypass login limit
    assert (
        get_client_ip(_fake_request("10.0.0.1", "8.8.8.8, 203.0.113.55"))
        == get_client_ip(_fake_request("10.0.0.1", "9.9.9.9, 203.0.113.55"))
    )


def test_sliding_window_resets_after_window_expires():
    current_time = [1000.0]
    limiter = SlidingWindowRateLimiter(time_fn=lambda: current_time[0])

    assert limiter.check("k", limit=2, window_seconds=60) == (True, 0)
    current_time[0] = 1010.0
    assert limiter.check("k", limit=2, window_seconds=60) == (True, 0)

    allowed, retry_after = limiter.check("k", limit=2, window_seconds=60)
    assert allowed is False
    assert retry_after == 50

    # Advance past oldest timestamp window
    current_time[0] = 1061.0
    assert limiter.check("k", limit=2, window_seconds=60) == (True, 0)


def test_rate_limit_can_be_disabled_via_env(client, monkeypatch):
    monkeypatch.setenv("RATE_LIMIT_ENABLED", "false")
    payload = {"email": "nobody@example.com", "password": "wrong-password"}
    for _ in range(15):
        resp = client.post("/api/auth/login", json=payload)
        assert resp.status_code == 401
