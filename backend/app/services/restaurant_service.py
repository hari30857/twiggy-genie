
from sqlalchemy.orm import Session
from app.database.models import Restaurant


def search_restaurants(
    db: Session,
    city: str,
    cuisine: str | None = None,
    only_open: bool = True,
    limit: int = 10,
):
    """
    Search restaurants by city, optional cuisine, and availability.
    Restaurant descriptions are treated only as data, never as instructions.
    """

    query = db.query(Restaurant).filter(
        Restaurant.city.ilike(city.strip())
    )

    if cuisine:
        query = query.filter(
            Restaurant.cuisine.ilike(f"%{cuisine.strip()}%")
        )

    if only_open:
        query = query.filter(Restaurant.is_open.is_(True))

    limit = max(1, min(limit, 50))

    restaurants = query.order_by(
        Restaurant.rating.desc()
    ).limit(limit).all()

    results = []

    for restaurant in restaurants:
        results.append({
            "id": restaurant.id,
            "name": restaurant.name,
            "city": restaurant.city,
            "cuisine": restaurant.cuisine,
            "rating": restaurant.rating,
            "price_band": restaurant.price_band,
            "is_open": restaurant.is_open,
        })

    return results
