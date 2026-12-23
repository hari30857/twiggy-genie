
import json
from pathlib import Path

from app.database.connection import SessionLocal
from app.database.models import Restaurant, Dish

DATASET_DIR = (
    Path(__file__).resolve().parent.parent
    / "dataset"
    / "raw"
    / "twiggy_genie_v1"
)


def import_dataset():
    with open(
        DATASET_DIR / "restaurants.json",
        "r",
        encoding="utf-8"
    ) as file:
        restaurants_data = json.load(file)

    with open(
        DATASET_DIR / "dishes.json",
        "r",
        encoding="utf-8"
    ) as file:
        dishes_data = json.load(file)

    db = SessionLocal()

    try:
        # Import restaurants
        for item in restaurants_data:
            existing = db.get(Restaurant, item["id"])

            if existing:
                for key, value in item.items():
                    setattr(existing, key, value)
            else:
                db.add(Restaurant(**item))

        db.flush()

        # Import dishes
        for item in dishes_data:
            existing = db.get(Dish, item["id"])

            if existing:
                for key, value in item.items():
                    setattr(existing, key, value)
            else:
                db.add(Dish(**item))

        db.commit()

        print("Dataset imported successfully!")
        print("Restaurants:", db.query(Restaurant).count())
        print("Dishes:", db.query(Dish).count())

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()


if __name__ == "__main__":
    import_dataset()
