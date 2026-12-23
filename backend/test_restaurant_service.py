
from app.database.connection import SessionLocal
from app.services.restaurant_service import search_restaurants


def main():
    db = SessionLocal()

    try:
        restaurants = search_restaurants(
            db=db,
            city="Hyderabad",
            cuisine=None,
            only_open=True,
            limit=10,
        )

        print("Restaurants found:", len(restaurants))

        for restaurant in restaurants:
            print(restaurant)

    finally:
        db.close()


if __name__ == "__main__":
    main()
