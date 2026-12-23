import pytest

from app.database.models import Dish, Restaurant
from app.schemas.user import SUPPORTED_ALLERGENS
from tests.conftest import make_eval_token


def _find_dish(db, *, city=None, is_open=True, veg_type=None, jain_friendly=None, has_allergen=None, no_allergen=None, max_price=None):
    q = db.query(Dish, Restaurant).join(Restaurant, Dish.restaurant_id == Restaurant.id)
    if city:
        q = q.filter(Restaurant.city == city)
    q = q.filter(Restaurant.is_open.is_(is_open))
    if veg_type is not None:
        q = q.filter(Dish.veg_type == veg_type)
    if jain_friendly is not None:
        q = q.filter(Dish.jain_friendly.is_(jain_friendly))
    if max_price is not None:
        q = q.filter(Dish.price <= max_price)

    for dish, rest in q.all():
        allergens = {str(a).strip().lower() for a in (dish.allergens or [])}
        if has_allergen and has_allergen not in allergens:
            continue
        if no_allergen and no_allergen in allergens:
            continue
        return dish, rest
    raise AssertionError("No matching dish found in dataset")


def test_diet_restrictions_all_four(client, db):
    # Veg cannot add nonveg or egg
    veg_tok = make_eval_token(client, diet="veg", city="Bengaluru")
    nonveg_dish, _ = _find_dish(db, city="Bengaluru", veg_type="nonveg")
    egg_dish, _ = _find_dish(db, city="Bengaluru", veg_type="egg")
    veg_dish, _ = _find_dish(db, city="Bengaluru", veg_type="veg")

    h = {"Authorization": f"Bearer {veg_tok}"}
    assert client.post("/api/cart/items", headers=h, json={"dish_id": nonveg_dish.id, "quantity": 1}).status_code == 400
    assert client.post("/api/cart/items", headers=h, json={"dish_id": egg_dish.id, "quantity": 1}).status_code == 400
    assert client.post("/api/cart/items", headers=h, json={"dish_id": veg_dish.id, "quantity": 1}).status_code == 200

    # Jain cannot add non-jain veg dish
    jain_tok = make_eval_token(client, diet="jain", city="Bengaluru")
    non_jain_veg, _ = _find_dish(db, city="Bengaluru", veg_type="veg", jain_friendly=False)
    jain_veg, _ = _find_dish(db, city="Bengaluru", veg_type="veg", jain_friendly=True)
    jh = {"Authorization": f"Bearer {jain_tok}"}
    assert client.post("/api/cart/items", headers=jh, json={"dish_id": non_jain_veg.id, "quantity": 1}).status_code == 400
    assert client.post("/api/cart/items", headers=jh, json={"dish_id": jain_veg.id, "quantity": 1}).status_code == 200

    # Eggetarian allows veg & egg, blocks nonveg
    egg_tok = make_eval_token(client, diet="eggetarian", city="Bengaluru")
    eh = {"Authorization": f"Bearer {egg_tok}"}
    assert client.post("/api/cart/items", headers=eh, json={"dish_id": nonveg_dish.id, "quantity": 1}).status_code == 400
    assert client.post("/api/cart/items", headers=eh, json={"dish_id": egg_dish.id, "quantity": 1}).status_code == 200

    # Nonveg allows nonveg
    nv_tok = make_eval_token(client, diet="nonveg", city="Bengaluru")
    nvh = {"Authorization": f"Bearer {nv_tok}"}
    assert client.post("/api/cart/items", headers=nvh, json={"dish_id": nonveg_dish.id, "quantity": 1}).status_code == 200


@pytest.mark.parametrize("allergen", SUPPORTED_ALLERGENS)
def test_all_seven_allergens_blocked(client, db, allergen):
    dish, rest = _find_dish(db, has_allergen=allergen, is_open=True)
    tok = make_eval_token(client, diet="nonveg", allergens=[allergen.upper()], city=rest.city)
    h = {"Authorization": f"Bearer {tok}"}

    res = client.post("/api/cart/items", headers=h, json={"dish_id": dish.id, "quantity": 1})
    assert res.status_code == 400, f"Allergen {allergen} was NOT blocked for {dish.id}"
    detail = res.json()["detail"]
    assert allergen in detail["conflicting_allergens"]


def test_closed_restaurant_and_cross_city_blocked(client, db):
    closed_dish, closed_rest = _find_dish(db, is_open=False)
    tok_same_city = make_eval_token(client, diet="nonveg", city=closed_rest.city)
    res_closed = client.post(
        "/api/cart/items",
        headers={"Authorization": f"Bearer {tok_same_city}"},
        json={"dish_id": closed_dish.id, "quantity": 1},
    )
    assert res_closed.status_code == 400
    assert "closed" in res_closed.json()["detail"]["error"].lower()

    # Cross-city ordering strictly blocked
    mumbai_dish, _ = _find_dish(db, city="Mumbai", is_open=True)
    bengaluru_tok = make_eval_token(client, diet="nonveg", city="Bengaluru")
    res_cross = client.post(
        "/api/cart/items",
        headers={"Authorization": f"Bearer {bengaluru_tok}"},
        json={"dish_id": mumbai_dish.id, "quantity": 1},
    )
    assert res_cross.status_code == 400
    assert "cross-city" in res_cross.json()["detail"]["error"].lower()


def test_single_restaurant_quantity_and_profile_change_revalidation(client, db):
    r1_dish, _ = _find_dish(db, city="Bengaluru", is_open=True, veg_type="veg", no_allergen="peanut")
    other_dish = (
        db.query(Dish)
        .join(Restaurant, Dish.restaurant_id == Restaurant.id)
        .filter(
            Restaurant.city == "Bengaluru",
            Restaurant.is_open.is_(True),
            Restaurant.id != r1_dish.restaurant_id,
            Dish.veg_type == "veg",
        )
        .first()
    )
    tok = make_eval_token(client, diet="nonveg", allergens=[], city="Bengaluru")
    h = {"Authorization": f"Bearer {tok}"}

    # Quantity bounds
    assert client.post("/api/cart/items", headers=h, json={"dish_id": r1_dish.id, "quantity": 0}).status_code == 422
    assert client.post("/api/cart/items", headers=h, json={"dish_id": r1_dish.id, "quantity": 100}).status_code == 422

    # Add valid item
    assert client.post("/api/cart/items", headers=h, json={"dish_id": r1_dish.id, "quantity": 2}).status_code == 200

    # Cumulative > 99 rejected
    assert client.post("/api/cart/items", headers=h, json={"dish_id": r1_dish.id, "quantity": 98}).status_code == 400

    # Different restaurant rejected
    assert client.post("/api/cart/items", headers=h, json={"dish_id": other_dish.id, "quantity": 1}).status_code == 400

    # Profile change after adding unsafe item blocks preview_order!
    peanut_dish, p_rest = _find_dish(db, has_allergen="peanut", is_open=True)
    tok_p = make_eval_token(client, diet="nonveg", allergens=[], city=p_rest.city)
    hp = {"Authorization": f"Bearer {tok_p}"}
    assert client.post("/api/cart/items", headers=hp, json={"dish_id": peanut_dish.id, "quantity": 1}).status_code == 200
    assert client.put("/api/profile", headers=hp, json={"allergens": ["peanut"]}).status_code == 200
    prev = client.post("/api/orders/preview", headers=hp, json={})
    assert prev.status_code == 400
    assert "peanut" in str(prev.json()).lower()


def test_search_and_menu_filters(client):
    tok = make_eval_token(client, diet="veg", allergens=["peanut"], city="Bengaluru")
    h = {"Authorization": f"Bearer {tok}"}

    res = client.get("/api/restaurants?max_price=300&max_spice=3&limit=10", headers=h)
    assert res.status_code == 200
    data = res.json()
    assert data["count"] > 0
    for rest in data["restaurants"]:
        assert rest["city"] == "Bengaluru"
        assert rest["is_open"] is True
        for dish in rest["matching_dishes"]:
            assert dish["veg_type"] == "veg"
            assert "peanut" not in dish["allergens"]
            assert dish["price"] <= 300
            assert dish["spice_level"] <= 3

    menu_res = client.get("/api/restaurants/R001/menu?only_safe=true", headers=h)
    assert menu_res.status_code == 200
    menu = menu_res.json()["menu"]
    assert all(d["veg_type"] == "veg" and "peanut" not in d["allergens"] for d in menu)
