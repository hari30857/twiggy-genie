
from sqlalchemy.orm import Session

from app.database.models import (
    Cart,
    CartItem,
    Dish,
    Restaurant,
    UserProfile,
)


def add_to_cart(
    db: Session,
    user_id: str,
    dish_id: str,
    quantity: int = 1,
):
    """
    Add a dish to the authenticated user's active cart.

    Enforces dietary preferences, allergen restrictions,
    restaurant availability and cart ownership.
    """

    # 1. Validate quantity
    if quantity < 1 or quantity > 99:
        return {"success": False, "error": "Quantity must be between 1 and 99."}

    # 2. Find the user's profile
    profile = db.query(UserProfile).filter(
        UserProfile.user_id == user_id
    ).first()

    if not profile:
        return {"success": False, "error": "User profile not found."}

    # 3. Find the requested dish
    dish = db.query(Dish).filter(
        Dish.id == dish_id
    ).first()

    if not dish:
        return {"success": False, "error": "Dish not found."}

    # 4. Find the restaurant
    restaurant = db.query(Restaurant).filter(
        Restaurant.id == dish.restaurant_id
    ).first()

    if not restaurant:
        return {"success": False, "error": "Restaurant not found."}

    if not restaurant.is_open:
        return {
            "success": False,
            "error": "This restaurant is currently closed and cannot accept orders."
        }

    # 5. Enforce dietary restrictions
    diet = (profile.diet or "veg").lower()
    veg_type = (dish.veg_type or "").lower()

    if diet == "veg" and veg_type != "veg":
        return {
            "success": False,
            "error": "This dish does not match your vegetarian diet."
        }

    if diet == "jain" and (
        veg_type != "veg" or not dish.jain_friendly
    ):
        return {
            "success": False,
            "error": "This dish does not meet your Jain dietary requirements."
        }

    if diet == "eggetarian" and veg_type not in ("veg", "egg"):
        return {
            "success": False,
            "error": "This dish does not match your eggetarian diet."
        }

    if diet not in ("veg", "jain", "eggetarian", "nonveg"):
        return {
            "success": False,
            "error": "Invalid dietary preference in user profile."
        }

    # 6. Enforce allergen restrictions
    user_allergens = {
        str(item).strip().lower()
        for item in (profile.allergens or [])
    }

    dish_allergens = {
        str(item).strip().lower()
        for item in (dish.allergens or [])
    }

    conflicting_allergens = user_allergens.intersection(dish_allergens)

    if conflicting_allergens:
        return {
            "success": False,
            "error": "This dish contains allergens in your restricted list.",
            "conflicting_allergens": sorted(conflicting_allergens),
        }

    # 7. Find the user's active cart
    cart = db.query(Cart).filter(
        Cart.user_id == user_id,
        Cart.status == "active",
    ).first()

    if cart and cart.restaurant_id != restaurant.id:
        return {
            "success": False,
            "error": "Your active cart belongs to another restaurant. Please clear or complete it before adding dishes from a different restaurant."
        }

    # 8. Create a cart if one does not exist
    if not cart:
        cart = Cart(
            user_id=user_id,
            restaurant_id=restaurant.id,
            status="active",
        )
        db.add(cart)
        db.flush()

    # 9. Add dish or increase its quantity
    cart_item = db.query(CartItem).filter(
        CartItem.cart_id == cart.id,
        CartItem.dish_id == dish.id,
    ).first()

    if cart_item:
        if cart_item.quantity + quantity > 99:
            return {
                "success": False,
                "error": "Maximum quantity of 99 exceeded."
            }

        cart_item.quantity += quantity
    else:
        cart_item = CartItem(
            cart_id=cart.id,
            dish_id=dish.id,
            quantity=quantity,
            unit_price=dish.price,
        )
        db.add(cart_item)

    db.flush()

    # 10. Calculate cart total
    items = db.query(CartItem).filter(
        CartItem.cart_id == cart.id
    ).all()

    total = sum(
        item.quantity * item.unit_price
        for item in items
    )

    db.commit()

    return {
        "success": True,
        "message": "Dish added to cart successfully.",
        "cart_id": cart.id,
        "restaurant": restaurant.name,
        "dish": dish.name,
        "quantity_added": quantity,
        "total_items": sum(item.quantity for item in items),
        "cart_total": total,
    }
