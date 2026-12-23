
from sqlalchemy.orm import Session
from app.database.models import Dish, Restaurant


def get_menu(
    db: Session,
    restaurant_id: str,
    limit: int = 100,
):
    """
    Retrieve menu items for a specific restaurant.
    """

    restaurant = db.query(Restaurant).filter(
        Restaurant.id == restaurant_id
    ).first()

    if not restaurant:
        return {
            "error": "Restaurant not found",
            "restaurant_id": restaurant_id,
        }

    dishes = db.query(Dish).filter(
        Dish.restaurant_id == restaurant_id
    ).order_by(Dish.name).limit(max(1, min(limit, 200))).all()

    return {
        "restaurant": {
            "id": restaurant.id,
            "name": restaurant.name,
            "city": restaurant.city,
            "is_open": restaurant.is_open,
        },
        "total_dishes_returned": len(dishes),
        "menu": [
            {
                "id": dish.id,
                "name": dish.name,
                "veg_type": dish.veg_type,
                "jain_friendly": dish.jain_friendly,
                "spice_level": dish.spice_level,
                "allergens": dish.allergens or [],
                "price": dish.price,
                "prep_minutes": dish.prep_minutes,
                "rating": dish.rating,
            }
            for dish in dishes
        ],
    }
