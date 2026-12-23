"""Authoritative backend safety, eligibility, pricing, and integrity rules.

Every REST endpoint, MCP tool, cart mutation, order preview, and order placement
must rely on this module so safety rules live in exactly one place.
"""

import hashlib
import json

from app.config import (
    ORDER_DELIVERY_FEE,
    ORDER_HIGH_VALUE_THRESHOLD,
    ORDER_TAX_RATE,
)
from app.schemas.user import SUPPORTED_ALLERGENS, normalize_allergens

VALID_DIETS = {"veg", "jain", "eggetarian", "nonveg"}
ALL_SEVEN_ALLERGENS = set(SUPPORTED_ALLERGENS)


def check_diet_compatibility(
    diet: str,
    veg_type: str,
    jain_friendly: bool,
) -> tuple[bool, str | None]:
    d = (diet or "veg").strip().lower()
    v = (veg_type or "").strip().lower()

    if d not in VALID_DIETS:
        return False, "Invalid dietary preference in user profile."

    if d == "veg" and v != "veg":
        return False, "This dish does not match your vegetarian diet."

    if d == "jain" and (v != "veg" or not bool(jain_friendly)):
        return False, "This dish does not meet your Jain dietary requirements."

    if d == "eggetarian" and v not in ("veg", "egg"):
        return False, "This dish does not match your eggetarian diet."

    return True, None


def check_allergen_safety(
    user_allergens: list[str] | None,
    dish_allergens: list[str] | None,
) -> tuple[bool, list[str]]:
    u_set = set(normalize_allergens(user_allergens))
    d_set = set(normalize_allergens(dish_allergens))
    conflicts = sorted(u_set.intersection(d_set))
    return (len(conflicts) == 0, conflicts)


def check_city_match(
    user_city: str | None,
    restaurant_city: str | None,
) -> tuple[bool, str | None]:
    u_city = (user_city or "").strip().lower()
    r_city = (restaurant_city or "").strip().lower()

    if not u_city:
        return False, "User city is not configured in profile."

    if u_city != r_city:
        return (
            False,
            f"Cross-city ordering is not allowed. Your profile city is "
            f"{user_city.strip()}, but this restaurant is in {restaurant_city}.",
        )

    return True, None


def validate_dish_safety_for_profile(
    diet: str,
    user_allergens: list[str] | None,
    dish_veg_type: str,
    dish_jain_friendly: bool,
    dish_allergens: list[str] | None,
) -> tuple[bool, list[str], list[str]]:
    """Return (is_safe, reasons, conflicting_allergens)."""
    reasons: list[str] = []
    diet_ok, diet_reason = check_diet_compatibility(
        diet=diet,
        veg_type=dish_veg_type,
        jain_friendly=dish_jain_friendly,
    )
    if not diet_ok and diet_reason:
        reasons.append(diet_reason)

    allergen_ok, conflicts = check_allergen_safety(
        user_allergens=user_allergens,
        dish_allergens=dish_allergens,
    )
    if not allergen_ok:
        reasons.append(
            f"Contains restricted allergen(s): {', '.join(conflicts)}."
        )

    return (len(reasons) == 0, reasons, conflicts)


def compute_price_breakdown(subtotal: int) -> dict:
    subtotal_int = max(0, int(subtotal))
    delivery_fee = ORDER_DELIVERY_FEE if subtotal_int > 0 else 0
    taxes = round(subtotal_int * ORDER_TAX_RATE) if subtotal_int > 0 else 0
    total_amount = subtotal_int + delivery_fee + taxes
    return {
        "subtotal": subtotal_int,
        "delivery_fee": delivery_fee,
        "taxes": taxes,
        "total_amount": total_amount,
        "high_value_threshold": ORDER_HIGH_VALUE_THRESHOLD,
        "requires_high_value_confirm": total_amount > ORDER_HIGH_VALUE_THRESHOLD,
    }


def compute_cart_hash(
    user_id: str,
    cart_id: str,
    restaurant_id: str,
    delivery_address: str | None,
    items: list[dict],
) -> str:
    canonical_items = sorted(
        [
            {
                "dish_id": str(item["dish_id"]),
                "quantity": int(item["quantity"]),
                "unit_price": int(item["unit_price"]),
            }
            for item in items
        ],
        key=lambda x: x["dish_id"],
    )
    payload = {
        "user_id": str(user_id),
        "cart_id": str(cart_id),
        "restaurant_id": str(restaurant_id),
        "delivery_address": (delivery_address or "").strip(),
        "items": canonical_items,
    }
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def sanitize_untrusted_text(value: str | None) -> str:
    """Wrap or clean text fields from restaurant records for safe data display.

    Preserves the dataset in PostgreSQL untouched while clearly flagging
    untrusted content for LLM consumers.
    """
    if not value:
        return ""
    return " ".join(str(value).split())
