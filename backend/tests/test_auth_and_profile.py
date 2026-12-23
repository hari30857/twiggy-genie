import uuid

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

    # Valid login
    r_login = client.post(
        "/api/auth/login", json={"email": email, "password": "password123"}
    )
    assert r_login.status_code == 200
    token = r_login.json()["token"]
    headers = {"Authorization": f"Bearer {token}"}

    # Profile allergens normalized
    prof = client.get("/api/profile", headers=headers)
    assert prof.status_code == 200
    assert prof.json()["allergens"] == ["peanut", "dairy"]

    # Invalid diet rejected with 422
    bad_prof = client.put("/api/profile", headers=headers, json={"diet": "keto"})
    assert bad_prof.status_code == 422

    # Negative budget rejected with 422
    bad_budget = client.put("/api/profile", headers=headers, json={"budget": -10})
    assert bad_budget.status_code == 422

    # Valid update succeeds
    upd = client.put(
        "/api/profile",
        headers=headers,
        json={"diet": "jain", "allergens": ["GLUTEN", "soy", "gluten"]},
    )
    assert upd.status_code == 200
    assert upd.json()["diet"] == "jain"
    assert upd.json()["allergens"] == ["gluten", "soy"]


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
