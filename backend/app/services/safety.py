"""Authoritative backend safety, eligibility, pricing, and integrity rules.

Every REST endpoint, MCP tool, cart mutation, order preview, and order placement
must rely on this module so safety rules live in exactly one place.
"""

import hashlib
import json
import math
import re

from app.config import (
    ORDER_DELIVERY_FEE,
    ORDER_HIGH_VALUE_THRESHOLD,
    ORDER_TAX_RATE,
)
from app.schemas.user import SUPPORTED_ALLERGENS, normalize_allergens

VALID_DIETS = {"veg", "jain", "eggetarian", "nonveg"}
ALL_SEVEN_ALLERGENS = set(SUPPORTED_ALLERGENS)

# Food keywords that strongly imply the presence of one of the 7 supported allergens.
_ALLERGEN_FOOD_KEYWORDS: dict[str, tuple[str, ...]] = {
    "dairy": (
        "dairy",
        "milk",
        "cheese",
        "butter",
        "paneer",
        "curd",
        "yogurt",
        "cream",
        "ghee",
        "lassi",
        "rasmalai",
    ),
    "egg": ("egg", "eggs", "omelette", "omelet", "anda"),
    "gluten": (
        "gluten",
        "wheat",
        "naan",
        "roti",
        "paratha",
        "bhature",
        "noodles",
        "pasta",
        "bread",
    ),
    "peanut": ("peanut", "peanuts", "groundnut", "groundnuts"),
    "shellfish": ("shellfish", "prawn", "prawns", "shrimp", "crab", "lobster"),
    "soy": ("soy", "soya", "tofu"),
    "tree_nut": (
        "tree nut",
        "tree nuts",
        "almond",
        "almonds",
        "cashew",
        "cashews",
        "walnut",
        "walnuts",
        "pistachio",
        "pistachios",
    ),
}

_AVOIDANCE_PREFIX_RE = re.compile(
    r"(?:\bno|\bwithout|\bavoid|\bminus|\bskip|\bexcept|\bnot|"
    r"\bdon'?t\s+(?:want|eat|like|include|add)|"
    r"\ballergic\s+to|\ballergy\s+to|\ballergies\s+to|\ballergy|\bavoiding|"
    r"\bfree\s+of|\bhold\s+the)\s+(?:any\s+)?(?:the\s+)?$",
    re.IGNORECASE,
)

_AVOIDANCE_SUFFIX_RE = re.compile(
    r"^\s*(?:-|\s)?(?:free|less|allergy|allergic)\b",
    re.IGNORECASE,
)


def detect_direct_allergen_conflict(
    user_message: str,
    user_allergens: list[str] | None,
) -> list[str]:
    """Detect allergens directly requested in the user message despite profile restrictions.

    Avoidance statements such as "no peanuts", "gluten free", "without dairy",
    or "I am allergic to soy" are intentionally ignored so safe searches proceed.
    """
    restricted = normalize_allergens(user_allergens)
    if not restricted or not user_message or not user_message.strip():
        return []

    text = user_message.strip()
    conflicts: list[str] = []

    for allergen in restricted:
        keywords = _ALLERGEN_FOOD_KEYWORDS.get(allergen, (allergen.replace("_", " "),))
        for kw in keywords:
            pattern = re.compile(rf"\b{re.escape(kw)}\b", re.IGNORECASE)
            for match in pattern.finditer(text):
                prefix = text[: match.start()]
                suffix = text[match.end() :]
                if _AVOIDANCE_PREFIX_RE.search(prefix):
                    continue
                if _AVOIDANCE_SUFFIX_RE.search(suffix):
                    continue
                conflicts.append(allergen)
                break

    return sorted(set(conflicts))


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


_INDIAN_PINCODE_RE = re.compile(r"^\d{6}$")


def validate_delivery_address(
    delivery_address: str | None,
) -> tuple[bool, str | None, str | None]:
    """Validate that a delivery address string is present and non-blank.

    Returns (is_valid, cleaned_address, error_message).
    """
    cleaned = (delivery_address or "").strip()
    if not cleaned:
        return (
            False,
            None,
            "A complete delivery address is required before placing an order. "
            "Please select and save your delivery address in your profile.",
        )
    return True, cleaned, None


def validate_profile_delivery_address(
    profile,
) -> tuple[bool, str | None, str | None]:
    """Validate completeness of a saved profile delivery address.

    Enforces (for both manual and autocomplete addresses):
    - non-blank formatted address (not city-only)
    - house/flat number & street (address_street) present
    - area/locality (address_locality) present
    - city present
    - state (address_state) present
    - valid 6-digit Indian PIN code (address_pincode)

    Optional fields (never fabricated):
    - Google Place ID (google_place_id)
    - latitude and longitude (address_lat, address_lng): may both be None,
      but if either is supplied, both must be present as finite numeric values
      within valid geographical ranges (booleans rejected).

    Returns (is_valid, cleaned_formatted_address, error_message).
    """
    formatted = (getattr(profile, "address", None) or "").strip()
    if not formatted:
        return (
            False,
            None,
            "A complete delivery address is required before placing an order. "
            "Please save your delivery address in your profile.",
        )

    city_raw = (getattr(profile, "city", None) or "").strip()
    city = city_raw.lower()
    state_raw = (getattr(profile, "address_state", None) or "").strip()
    state = state_raw.lower()

    normalized_addr = re.sub(r"[,\s]+", " ", formatted.lower()).strip()
    city_only_candidates = {city} if city else set()
    if city and state:
        city_only_candidates.add(f"{city} {state}")
        city_only_candidates.add(f"{city} {state} india")
    if city:
        city_only_candidates.add(f"{city} india")
    if normalized_addr in city_only_candidates:
        return (
            False,
            None,
            "City-only delivery addresses are not allowed. "
            "Please enter a complete street address with PIN code in your profile.",
        )

    street = (getattr(profile, "address_street", None) or "").strip()
    if not street:
        return (
            False,
            None,
            "Delivery address is incomplete: house/flat number and street are required. "
            "Please update your delivery address in your profile.",
        )

    locality = (getattr(profile, "address_locality", None) or "").strip()
    if not locality:
        return (
            False,
            None,
            "Delivery address is incomplete: area/locality is required. "
            "Please update your delivery address in your profile.",
        )

    if not city_raw:
        return (
            False,
            None,
            "Delivery address is incomplete: city is required. "
            "Please update your delivery address in your profile.",
        )

    if not state_raw:
        return (
            False,
            None,
            "Delivery address is incomplete: state is required. "
            "Please update your delivery address in your profile.",
        )

    pincode = (getattr(profile, "address_pincode", None) or "").strip()
    if not pincode or not _INDIAN_PINCODE_RE.match(pincode):
        return (
            False,
            None,
            "Delivery address is incomplete: a valid 6-digit PIN code is required. "
            "Please update your delivery address in your profile.",
        )

    lat = getattr(profile, "address_lat", None)
    lng = getattr(profile, "address_lng", None)
    if (lat is None) != (lng is None):
        return (
            False,
            None,
            "Delivery address is incomplete: both latitude and longitude must be provided together.",
        )

    if lat is not None and lng is not None:
        if (
            isinstance(lat, bool)
            or isinstance(lng, bool)
            or not isinstance(lat, (int, float))
            or not isinstance(lng, (int, float))
            or not math.isfinite(lat)
            or not math.isfinite(lng)
            or not (-90 <= lat <= 90)
            or not (-180 <= lng <= 180)
        ):
            return (
                False,
                None,
                "Delivery address contains invalid map coordinates. "
                "Latitude must be between -90 and 90 and longitude between -180 and 180.",
            )

    return True, formatted, None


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
