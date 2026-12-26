from datetime import datetime, timedelta, timezone

from app.database.models import Dish, Order, OrderConfirmation, Restaurant
from app.services.order_service import cancel_order, track_order
from tests.conftest import make_eval_token


def _safe_bengaluru_dish(db, min_price=0, max_price=1000):
    return (
        db.query(Dish)
        .join(Restaurant, Dish.restaurant_id == Restaurant.id)
        .filter(
            Restaurant.city == "Bengaluru",
            Restaurant.is_open.is_(True),
            Dish.veg_type == "veg",
            Dish.price >= min_price,
            Dish.price <= max_price,
        )
        .first()
    )


def _valid_bengaluru_addr(
    address: str = "12 MG Road, Indiranagar, Bengaluru, Karnataka 560038, India",
    street: str = "12 MG Road",
    locality: str = "Indiranagar",
    state: str = "Karnataka",
    pincode: str = "560038",
    lat: float = 12.9716,
    lng: float = 77.6412,
    place_id: str = "ChIJbU60yXAWrjsR4E9-UejD3_g",
) -> dict:
    return {
        "address": address,
        "address_street": street,
        "address_locality": locality,
        "address_state": state,
        "address_pincode": pincode,
        "address_lat": lat,
        "address_lng": lng,
        "google_place_id": place_id,
    }


def test_confirmation_security_reuse_tamper_expiry_wrong_user(client, db):
    dish = _safe_bengaluru_dish(db, max_price=350)
    tok1 = make_eval_token(
        client,
        diet="veg",
        city="Bengaluru",
        budget=500,
        **_valid_bengaluru_addr(),
    )
    tok2 = make_eval_token(
        client,
        diet="veg",
        city="Bengaluru",
        budget=500,
        **_valid_bengaluru_addr(
            address="45 Church Street, Shanthala Nagar, Bengaluru, Karnataka 560001, India",
            street="45 Church Street",
            locality="Shanthala Nagar",
            pincode="560001",
            lat=12.9756,
            lng=77.6066,
            place_id="ChIJChurchStTestPlaceId001",
        ),
    )
    h1 = {"Authorization": f"Bearer {tok1}"}
    h2 = {"Authorization": f"Bearer {tok2}"}

    client.post("/api/cart/items", headers=h1, json={"dish_id": dish.id, "quantity": 1})
    prev = client.post("/api/orders/preview", headers=h1, json={}).json()
    cid = prev["confirmation_id"]

    # Wrong user cannot use tok1's confirmation_id
    r_wrong = client.post("/api/orders", headers=h2, json={"confirmation_id": cid})
    assert r_wrong.status_code == 400

    # Tampering cart invalidates confirmation_id hash
    client.patch(f"/api/cart/items/{dish.id}", headers=h1, json={"quantity": 2})
    r_tamper = client.post("/api/orders", headers=h1, json={"confirmation_id": cid})
    assert r_tamper.status_code == 400
    assert "changed" in str(r_tamper.json()).lower()

    # Fresh preview + expired confirmation fails
    prev2 = client.post("/api/orders/preview", headers=h1, json={}).json()
    cid2 = prev2["confirmation_id"]
    conf_row = db.get(OrderConfirmation, cid2)
    conf_row.expires_at = datetime.now(timezone.utc) - timedelta(minutes=1)
    db.commit()
    r_exp = client.post("/api/orders", headers=h1, json={"confirmation_id": cid2})
    assert r_exp.status_code == 400
    assert "expired" in str(r_exp.json()).lower()

    # Fresh preview succeeds once, reuse fails
    prev3 = client.post("/api/orders/preview", headers=h1, json={}).json()
    cid3 = prev3["confirmation_id"]
    r_ok = client.post("/api/orders", headers=h1, json={"confirmation_id": cid3})
    assert r_ok.status_code == 201
    order_id = r_ok.json()["order_id"]

    r_reuse = client.post("/api/orders", headers=h1, json={"confirmation_id": cid3})
    assert r_reuse.status_code == 400
    assert "used" in str(r_reuse.json()).lower()

    # Cross-user tracking & cancellation denied
    assert client.get(f"/api/orders/{order_id}", headers=h2).status_code == 404
    assert client.post(f"/api/orders/{order_id}/cancel", headers=h2, json={}).status_code == 404


def test_high_value_order_requires_second_confirmation(client, db):
    dish = _safe_bengaluru_dish(db, min_price=250)
    tok = make_eval_token(
        client,
        diet="veg",
        city="Bengaluru",
        budget=5000,
        **_valid_bengaluru_addr(
            address="100 Feet Road, Koramangala, Bengaluru, Karnataka 560034, India",
            street="100 Feet Road",
            locality="Koramangala",
            pincode="560034",
            lat=12.9352,
            lng=77.6245,
            place_id="ChIJKoramangalaTestPlace001",
        ),
    )
    h = {"Authorization": f"Bearer {tok}"}

    qty = max(1, (2200 // dish.price) + 1)
    assert client.post("/api/cart/items", headers=h, json={"dish_id": dish.id, "quantity": qty}).status_code == 200

    prev = client.post("/api/orders/preview", headers=h, json={}).json()
    assert prev["total_amount"] > 2000
    assert prev["requires_high_value_confirm"] is True
    cid = prev["confirmation_id"]

    # First call without confirm_high_value=True must be blocked (409)
    r_first = client.post("/api/orders", headers=h, json={"confirmation_id": cid, "confirm_high_value": False})
    assert r_first.status_code == 409
    assert r_first.json()["detail"]["requires_high_value_confirm"] is True

    # Second call with confirm_high_value=True succeeds
    r_second = client.post("/api/orders", headers=h, json={"confirmation_id": cid, "confirm_high_value": True})
    assert r_second.status_code == 201
    assert r_second.json()["status"] == "PLACED"


def test_order_lifecycle_and_cancellation_window(client, db):
    dish = _safe_bengaluru_dish(db, max_price=350)
    tok = make_eval_token(
        client,
        diet="veg",
        city="Bengaluru",
        budget=1000,
        **_valid_bengaluru_addr(
            address="22 Residency Road, Ashok Nagar, Bengaluru, Karnataka 560025, India",
            street="22 Residency Road",
            locality="Ashok Nagar",
            pincode="560025",
            lat=12.9719,
            lng=77.5999,
            place_id="ChIJResidencyTestPlace001",
        ),
    )
    h = {"Authorization": f"Bearer {tok}"}
    prof = client.get("/api/profile", headers=h).json()
    uid = prof["user_id"]

    client.post("/api/cart/items", headers=h, json={"dish_id": dish.id, "quantity": 1})
    cid = client.post("/api/orders/preview", headers=h, json={}).json()["confirmation_id"]
    order_id = client.post("/api/orders", headers=h, json={"confirmation_id": cid}).json()["order_id"]

    order_row = db.get(Order, order_id)
    base_time = order_row.placed_at
    if base_time.tzinfo is None:
        base_time = base_time.replace(tzinfo=timezone.utc)

    assert track_order(db, uid, order_id, now=base_time)["status"] == "PLACED"
    assert track_order(db, uid, order_id, now=base_time + timedelta(seconds=45))["status"] == "ACCEPTED"
    assert track_order(db, uid, order_id, now=base_time + timedelta(seconds=100))["status"] == "PREPARING"

    # Cancellation blocked once PREPARING
    late_cancel = cancel_order(db, uid, order_id, now=base_time + timedelta(seconds=100))
    assert late_cancel["success"] is False

    # Reaches OUT_FOR_DELIVERY then DELIVERED
    assert track_order(db, uid, order_id, now=base_time + timedelta(seconds=200))["status"] == "OUT_FOR_DELIVERY"
    assert track_order(db, uid, order_id, now=base_time + timedelta(seconds=350))["status"] == "DELIVERED"

    # New order cancelled within ACCEPTED window stays CANCELLED forever
    client.post("/api/cart/items", headers=h, json={"dish_id": dish.id, "quantity": 1})
    cid2 = client.post("/api/orders/preview", headers=h, json={}).json()["confirmation_id"]
    order_id2 = client.post("/api/orders", headers=h, json={"confirmation_id": cid2}).json()["order_id"]
    order_row2 = db.get(Order, order_id2)
    b2 = order_row2.placed_at.replace(tzinfo=timezone.utc) if order_row2.placed_at.tzinfo is None else order_row2.placed_at

    ok_cancel = cancel_order(db, uid, order_id2, reason="Changed mind", now=b2 + timedelta(seconds=20))
    assert ok_cancel["success"] is True
    assert ok_cancel["status"] == "CANCELLED"
    # Remains CANCELLED even long after delivery window
    assert track_order(db, uid, order_id2, now=b2 + timedelta(seconds=900))["status"] == "CANCELLED"


def test_delivery_address_missing_blank_and_valid(client, db):
    dish = _safe_bengaluru_dish(db, max_price=350)

    # 1. Missing address (None) blocked at preview even if body includes an address
    tok_missing = make_eval_token(client, diet="veg", city="Bengaluru", budget=1000, address=None)
    h_missing = {"Authorization": f"Bearer {tok_missing}"}
    assert client.post("/api/cart/items", headers=h_missing, json={"dish_id": dish.id, "quantity": 1}).status_code == 200

    prev_missing = client.post("/api/orders/preview", headers=h_missing, json={})
    assert prev_missing.status_code == 400
    assert prev_missing.json()["detail"]["requires_delivery_address"] is True
    assert "city center" not in str(prev_missing.json()).lower()

    prev_override = client.post(
        "/api/orders/preview",
        headers=h_missing,
        json={"delivery_address": "Flat 402, Green Park, Hyderabad"},
    )
    assert prev_override.status_code == 400
    assert prev_override.json()["detail"]["requires_delivery_address"] is True

    # 2. Blank / whitespace-only address blocked
    tok_blank = make_eval_token(client, diet="veg", city="Bengaluru", budget=1000, address="   ")
    h_blank = {"Authorization": f"Bearer {tok_blank}"}
    assert client.post("/api/cart/items", headers=h_blank, json={"dish_id": dish.id, "quantity": 1}).status_code == 200

    prev_blank = client.post("/api/orders/preview", headers=h_blank, json={})
    assert prev_blank.status_code == 400
    assert prev_blank.json()["detail"]["requires_delivery_address"] is True

    # 3. Incomplete addresses are strictly rejected at preview
    # 3a. City-only address
    assert (
        client.put(
            "/api/profile",
            headers=h_blank,
            json=_valid_bengaluru_addr(address="Bengaluru"),
        ).status_code
        == 200
    )
    prev_city_only = client.post("/api/orders/preview", headers=h_blank, json={})
    assert prev_city_only.status_code == 400
    assert prev_city_only.json()["detail"]["requires_delivery_address"] is True
    assert "city-only" in prev_city_only.json()["detail"]["error"].lower()

    # 3b. Missing PIN code and invalid PIN code
    for bad_pin in (None, "5600", "56003A"):
        assert (
            client.put(
                "/api/profile",
                headers=h_blank,
                json=_valid_bengaluru_addr(pincode=bad_pin),
            ).status_code
            == 200
        )
        prev_bad_pin = client.post("/api/orders/preview", headers=h_blank, json={})
        assert prev_bad_pin.status_code == 400
        assert "pin code" in prev_bad_pin.json()["detail"]["error"].lower()

    # 3c. Missing street
    assert (
        client.put(
            "/api/profile",
            headers=h_blank,
            json=_valid_bengaluru_addr(street=None),
        ).status_code
        == 200
    )
    prev_no_street = client.post("/api/orders/preview", headers=h_blank, json={})
    assert prev_no_street.status_code == 400
    assert "street" in prev_no_street.json()["detail"]["error"].lower()

    # 3d. Missing locality
    assert (
        client.put(
            "/api/profile",
            headers=h_blank,
            json=_valid_bengaluru_addr(locality=None),
        ).status_code
        == 200
    )
    prev_no_locality = client.post("/api/orders/preview", headers=h_blank, json={})
    assert prev_no_locality.status_code == 400
    assert "locality" in prev_no_locality.json()["detail"]["error"].lower()

    # 3e. Missing state
    assert (
        client.put(
            "/api/profile",
            headers=h_blank,
            json=_valid_bengaluru_addr(state=None),
        ).status_code
        == 200
    )
    prev_no_state = client.post("/api/orders/preview", headers=h_blank, json={})
    assert prev_no_state.status_code == 400
    assert "state" in prev_no_state.json()["detail"]["error"].lower()

    # 3f. Only one coordinate supplied rejected
    assert (
        client.put(
            "/api/profile",
            headers=h_blank,
            json=_valid_bengaluru_addr(lat=12.9716, lng=None),
        ).status_code
        == 200
    )
    prev_half_coords = client.post("/api/orders/preview", headers=h_blank, json={})
    assert prev_half_coords.status_code == 400
    assert "both latitude and longitude" in prev_half_coords.json()["detail"]["error"].lower()

    # 3g. Complete manual address accepted WITHOUT coordinates or Google Place ID
    manual_payload = _valid_bengaluru_addr(
        address="Ravi Kumar, No. 45, 5th Cross, Indiranagar, Bengaluru, Karnataka - 560038, India",
        street="No. 45, 5th Cross",
        locality="Indiranagar",
        state="Karnataka",
        pincode="560038",
        lat=None,
        lng=None,
        place_id=None,
    )
    upd_manual = client.put("/api/profile", headers=h_blank, json=manual_payload)
    assert upd_manual.status_code == 200
    assert upd_manual.json()["address_lat"] is None
    assert upd_manual.json()["address_lng"] is None
    assert upd_manual.json()["google_place_id"] is None
    prev_manual = client.post("/api/orders/preview", headers=h_blank, json={})
    assert prev_manual.status_code == 200
    assert prev_manual.json()["delivery_address"] == manual_payload["address"]

    # 4. Save valid Google-verified structured address via profile API -> preview returns complete saved address
    valid_payload = _valid_bengaluru_addr(
        address="Flat 4B, Lotus Residency, Road No. 12, Indiranagar, Bengaluru, Karnataka 560038, India",
        street="Flat 4B, Lotus Residency, Road No. 12",
        locality="Indiranagar",
        state="Karnataka",
        pincode="560038",
        lat=12.9716,
        lng=77.6412,
        place_id="ChIJValidLotusResidency001",
    )
    full_addr = valid_payload["address"]
    upd = client.put("/api/profile", headers=h_blank, json=valid_payload)
    assert upd.status_code == 200
    assert upd.json()["address"] == full_addr
    assert upd.json()["address_pincode"] == "560038"
    assert upd.json()["google_place_id"] == "ChIJValidLotusResidency001"

    # Blank explicit delivery_address arg is still rejected even when profile has an address
    prev_blank_arg = client.post("/api/orders/preview", headers=h_blank, json={"delivery_address": "   "})
    assert prev_blank_arg.status_code == 400
    assert prev_blank_arg.json()["detail"]["requires_delivery_address"] is True

    prev_ok = client.post("/api/orders/preview", headers=h_blank, json={})
    assert prev_ok.status_code == 200
    prev_data = prev_ok.json()
    assert prev_data["delivery_address"] == full_addr
    assert "city center" not in prev_data["delivery_address"].lower()
    cid = prev_data["confirmation_id"]

    # 5. Clearing profile address after preview clears metadata and blocks place_order
    cleared = client.put("/api/profile", headers=h_blank, json={"address": "   "})
    assert cleared.status_code == 200
    assert cleared.json()["google_place_id"] is None
    assert cleared.json()["address_lat"] is None
    place_after_clear = client.post("/api/orders", headers=h_blank, json={"confirmation_id": cid})
    assert place_after_clear.status_code == 400
    assert place_after_clear.json()["detail"]["requires_delivery_address"] is True

    # 6. Restoring valid address and placing with valid confirmation succeeds and stores full address
    assert client.put("/api/profile", headers=h_blank, json=valid_payload).status_code == 200
    placed = client.post("/api/orders", headers=h_blank, json={"confirmation_id": cid})
    assert placed.status_code == 201
    assert placed.json()["delivery_address"] == full_addr

    # 7. Legacy confirmation row with blank/missing delivery_address cannot be placed
    assert client.post("/api/cart/items", headers=h_blank, json={"dish_id": dish.id, "quantity": 1}).status_code == 200
    prev2 = client.post("/api/orders/preview", headers=h_blank, json={}).json()
    cid2 = prev2["confirmation_id"]
    conf_row = db.get(OrderConfirmation, cid2)
    conf_row.delivery_address = "   "
    db.commit()
    place_bad_conf = client.post("/api/orders", headers=h_blank, json={"confirmation_id": cid2})
    assert place_bad_conf.status_code == 400
    assert place_bad_conf.json()["detail"]["requires_delivery_address"] is True


def test_validate_profile_delivery_address_rejects_missing_city_and_invalid_coords():
    from types import SimpleNamespace
    from app.services.safety import validate_profile_delivery_address

    def _prof(**overrides):
        base = {
            "address": "No. 45, 5th Cross, Indiranagar, Bengaluru, Karnataka - 560038",
            "address_street": "No. 45, 5th Cross",
            "address_locality": "Indiranagar",
            "city": "Bengaluru",
            "address_state": "Karnataka",
            "address_pincode": "560038",
            "address_lat": None,
            "address_lng": None,
            "google_place_id": None,
        }
        base.update(overrides)
        return SimpleNamespace(**base)

    # Valid manual address without coords or Place ID
    ok, addr, err = validate_profile_delivery_address(_prof())
    assert ok is True and addr and err is None

    # Missing city
    ok, _, err = validate_profile_delivery_address(_prof(city="   "))
    assert ok is False and "city" in (err or "").lower()

    # Only one coordinate supplied
    for lat, lng in ((12.97, None), (None, 77.64)):
        ok, _, err = validate_profile_delivery_address(_prof(address_lat=lat, address_lng=lng))
        assert ok is False and "both latitude and longitude" in (err or "").lower()

    # Boolean, non-finite, string, and out-of-range coordinates rejected
    for lat, lng in (
        (True, 77.64),
        (12.97, False),
        (float("nan"), 77.64),
        (12.97, float("inf")),
        (float("-inf"), 77.64),
        ("12.97", 77.64),
        (91.0, 77.64),
        (-91.0, 77.64),
        (12.97, 181.0),
        (12.97, -181.0),
    ):
        ok, _, err = validate_profile_delivery_address(_prof(address_lat=lat, address_lng=lng))
        assert ok is False and "coordinates" in (err or "").lower()
