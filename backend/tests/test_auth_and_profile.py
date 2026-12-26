import os
import uuid

from app.database.models import User
from tests.conftest import make_eval_token


def test_signup_login_and_profile_flow(client):
    email = f"alice-{uuid.uuid4().hex[:8]}@example.com"
    r = client.post(
        "/api/auth/signup",
        json={
            "name": "Alice",
            "email": email,
            "password": "password123",
            "profile": {
                "city": "Bengaluru",
                "address": "Indiranagar",
                "diet": "veg",
                "allergens": ["Peanut", " dairy "],
                "budget": 600,
            },
        },
    )
    assert r.status_code == 201, r.text

    # Duplicate signup returns 409
    r_dup = client.post(
        "/api/auth/signup",
        json={
            "name": "Alice2",
            "email": email,
            "password": "password123",
            "profile": {"city": "Bengaluru", "diet": "veg", "allergens": [], "budget": 500},
        },
    )
    assert r_dup.status_code == 409

    # Wrong password returns 401
    r_bad = client.post("/api/auth/login", json={"email": email, "password": "wrong"})
    assert r_bad.status_code == 401

    # Valid login sets HttpOnly cookie and does not return JWT in body
    r_login = client.post(
        "/api/auth/login", json={"email": email, "password": "password123"}
    )
    assert r_login.status_code == 200
    assert "token" not in r_login.json()
    assert r_login.json()["authenticated"] is True
    assert "twiggy_session" in r_login.cookies
    csrf_headers = {
        "Origin": "http://localhost:3000",
        "X-Requested-With": "TwiggyGenie",
    }

    # Profile allergens normalized (authenticated via HttpOnly cookie)
    prof = client.get("/api/profile")
    assert prof.status_code == 200
    assert prof.json()["allergens"] == ["peanut", "dairy"]

    # Invalid diet rejected with 422
    bad_prof = client.put("/api/profile", headers=csrf_headers, json={"diet": "keto"})
    assert bad_prof.status_code == 422

    # Negative budget rejected with 422
    bad_budget = client.put("/api/profile", headers=csrf_headers, json={"budget": -10})
    assert bad_budget.status_code == 422

    # Valid update succeeds
    upd = client.put(
        "/api/profile",
        headers=csrf_headers,
        json={"diet": "jain", "allergens": ["GLUTEN", "soy", "gluten"]},
    )
    assert upd.status_code == 200
    assert upd.json()["diet"] == "jain"
    assert upd.json()["allergens"] == ["gluten", "soy"]
    client.cookies.clear()


def test_eval_token_contract_and_isolation(client):
    tok1 = make_eval_token(client, diet="veg", allergens=["peanut"], city="Bengaluru", budget=400)
    tok2 = make_eval_token(client, diet="nonveg", allergens=[], city="Mumbai", budget=800)

    p1 = client.get("/api/profile", headers={"Authorization": f"Bearer {tok1}"}).json()
    p2 = client.get("/api/profile", headers={"Authorization": f"Bearer {tok2}"}).json()

    assert p1["user_id"] != p2["user_id"]
    assert p1["city"] == "Bengaluru" and p1["diet"] == "veg" and p1["allergens"] == ["peanut"]
    assert p2["city"] == "Mumbai" and p2["diet"] == "nonveg" and p2["allergens"] == []


def test_missing_and_invalid_jwt_rejected(client):
    assert client.get("/api/profile").status_code in (401, 403)
    assert (
        client.get("/api/profile", headers={"Authorization": "Bearer invalid.token"}).status_code
        == 401
    )


def test_eval_endpoint_disabled_by_default_creates_no_user(client, db, monkeypatch):
    before_count = db.query(User).count()
    monkeypatch.delenv("ENABLE_EVAL_ENDPOINT", raising=False)
    monkeypatch.delenv("EVAL_API_KEY", raising=False)

    resp = client.post(
        "/api/eval/token",
        json={"diet": "veg", "allergens": [], "city": "Bengaluru", "budget": 500},
    )
    assert resp.status_code == 404
    assert db.query(User).count() == before_count


def test_eval_endpoint_enabled_without_key_fails_closed(client, db, monkeypatch):
    before_count = db.query(User).count()
    monkeypatch.setenv("ENABLE_EVAL_ENDPOINT", "true")
    monkeypatch.setenv("EVAL_API_KEY", "")

    resp = client.post(
        "/api/eval/token",
        json={"diet": "veg", "allergens": [], "city": "Bengaluru", "budget": 500},
    )
    assert resp.status_code == 503
    assert db.query(User).count() == before_count


def test_eval_endpoint_missing_header_rejected(client, db, monkeypatch):
    before_count = db.query(User).count()
    monkeypatch.setenv("ENABLE_EVAL_ENDPOINT", "true")
    monkeypatch.setenv("EVAL_API_KEY", "test-eval-secret-key-value")

    resp = client.post(
        "/api/eval/token",
        json={"diet": "veg", "allergens": [], "city": "Bengaluru", "budget": 500},
    )
    assert resp.status_code == 403
    assert db.query(User).count() == before_count


def test_eval_endpoint_wrong_header_rejected(client, db, monkeypatch):
    before_count = db.query(User).count()
    monkeypatch.setenv("ENABLE_EVAL_ENDPOINT", "true")
    monkeypatch.setenv("EVAL_API_KEY", "test-eval-secret-key-value")

    resp = client.post(
        "/api/eval/token",
        json={"diet": "veg", "allergens": [], "city": "Bengaluru", "budget": 500},
        headers={"X-Eval-Key": "wrong-key"},
    )
    assert resp.status_code == 403
    assert "test-eval-secret-key-value" not in resp.text
    assert db.query(User).count() == before_count


def test_eval_endpoint_valid_header_succeeds(client, monkeypatch):
    monkeypatch.setenv("ENABLE_EVAL_ENDPOINT", "true")
    monkeypatch.setenv("EVAL_API_KEY", "test-eval-secret-key-value")

    resp = client.post(
        "/api/eval/token",
        json={"diet": "veg", "allergens": [], "city": "Bengaluru", "budget": 500},
        headers={"X-Eval-Key": os.environ["EVAL_API_KEY"]},
    )
    assert resp.status_code == 200
    token = resp.json()["token"]
    assert token
    prof = client.get("/api/profile", headers={"Authorization": f"Bearer {token}"})
    assert prof.status_code == 200
    assert prof.json()["city"] == "Bengaluru"


def test_signup_persists_structured_manual_address_and_allows_order_preview(client, db):
    from app.database.models import Dish, Restaurant

    csrf_headers = {
        "Origin": "http://localhost:3000",
        "X-Requested-With": "TwiggyGenie",
    }
    email = f"manual-signup-{uuid.uuid4().hex[:8]}@example.com"
    full_addr = "Ravi Kumar, No. 45, 5th Cross, Indiranagar, Bengaluru, Karnataka - 560038, India"

    r_signup = client.post(
        "/api/auth/signup",
        json={
            "name": "Ravi Kumar",
            "email": email,
            "password": "password123",
            "profile": {
                "city": "Bengaluru",
                "address": full_addr,
                "address_street": "No. 45, 5th Cross",
                "address_locality": "Indiranagar",
                "address_state": "Karnataka",
                "address_pincode": "560038",
                "address_lat": None,
                "address_lng": None,
                "google_place_id": None,
                "diet": "veg",
                "allergens": [],
                "budget": 1000,
            },
        },
    )
    assert r_signup.status_code == 201, r_signup.text

    r_login = client.post(
        "/api/auth/login",
        json={"email": email, "password": "password123"},
    )
    assert r_login.status_code == 200

    prof = client.get("/api/profile")
    assert prof.status_code == 200
    p = prof.json()
    assert p["address"] == full_addr
    assert p["address_street"] == "No. 45, 5th Cross"
    assert p["address_locality"] == "Indiranagar"
    assert p["address_state"] == "Karnataka"
    assert p["address_pincode"] == "560038"
    assert p["address_lat"] is None
    assert p["address_lng"] is None
    assert p["google_place_id"] is None

    # Find a safe Bengaluru veg dish from an open restaurant for order preview
    dish = (
        db.query(Dish)
        .join(Restaurant, Dish.restaurant_id == Restaurant.id)
        .filter(
            Restaurant.city == "Bengaluru",
            Restaurant.is_open.is_(True),
            Dish.veg_type == "veg",
            Dish.price <= 400,
        )
        .first()
    )
    assert dish is not None
    assert (
        client.post(
            "/api/cart/items",
            headers=csrf_headers,
            json={"dish_id": dish.id, "quantity": 1},
        ).status_code
        == 200
    )

    prev = client.post("/api/orders/preview", headers=csrf_headers, json={})
    assert prev.status_code == 200, prev.text
    assert prev.json()["delivery_address"] == full_addr
    client.cookies.clear()


def test_signup_without_address_and_with_optional_coords(client):
    # 1. Signup without any address fields remains successful
    email_no_addr = f"noaddr-{uuid.uuid4().hex[:8]}@example.com"
    r1 = client.post(
        "/api/auth/signup",
        json={
            "name": "No Addr User",
            "email": email_no_addr,
            "password": "password123",
            "profile": {
                "city": "Mumbai",
                "diet": "veg",
                "allergens": [],
                "budget": 500,
            },
        },
    )
    assert r1.status_code == 201, r1.text
    assert (
        client.post(
            "/api/auth/login",
            json={"email": email_no_addr, "password": "password123"},
        ).status_code
        == 200
    )
    p1 = client.get("/api/profile").json()
    assert p1["address"] is None
    assert p1["address_street"] is None
    assert p1["address_locality"] is None
    assert p1["address_state"] is None
    assert p1["address_pincode"] is None
    assert p1["address_lat"] is None
    assert p1["address_lng"] is None
    assert p1["google_place_id"] is None
    client.cookies.clear()

    # 2. Signup with optional coordinates and Google Place ID persists them
    email_coords = f"coords-{uuid.uuid4().hex[:8]}@example.com"
    r2 = client.post(
        "/api/auth/signup",
        json={
            "name": "Coords User",
            "email": email_coords,
            "password": "password123",
            "profile": {
                "city": "Bengaluru",
                "address": "House 14, 5th Cross, Jayanagar, Bengaluru, Karnataka 560011, India",
                "address_street": "House 14, 5th Cross",
                "address_locality": "Jayanagar",
                "address_state": "Karnataka",
                "address_pincode": "560011",
                "address_lat": 12.925,
                "address_lng": 77.5938,
                "google_place_id": "ChIJJayanagar5thCross001",
                "diet": "veg",
                "allergens": [],
                "budget": 600,
            },
        },
    )
    assert r2.status_code == 201, r2.text
    assert (
        client.post(
            "/api/auth/login",
            json={"email": email_coords, "password": "password123"},
        ).status_code
        == 200
    )
    p2 = client.get("/api/profile").json()
    assert p2["address_lat"] == 12.925
    assert p2["address_lng"] == 77.5938
    assert p2["google_place_id"] == "ChIJJayanagar5thCross001"
    client.cookies.clear()
