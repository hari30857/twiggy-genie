
from app.database.connection import SessionLocal
from app.services.menu_service import get_menu


def main():
    db = SessionLocal()

    try:
        result = get_menu(
            db=db,
            restaurant_id="R001",
            limit=10,
        )

        print("Restaurant menu result:")
        print(result)

    finally:
        db.close()


if __name__ == "__main__":
    main()
