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


def test_confirmation_security_reuse_tamper_expiry_wrong_user(client, db):
    dish = _safe_bengaluru_dish(db, max_price=350)
    tok1 = make_eval_token(client, diet="veg", city="Bengaluru", budget=500)
    tok2 = make_eval_token(client, diet="veg", city="Bengaluru", budget=500)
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
    tok = make_eval_token(client, diet="veg", city="Bengaluru", budget=5000)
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
    tok = make_eval_token(client, diet="veg", city="Bengaluru", budget=1000)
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
