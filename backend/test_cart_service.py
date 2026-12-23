
from app.database.connection import SessionLocal
from app.database.models import User, UserProfile
from app.services.cart_service import add_to_cart


def main():
    db = SessionLocal()

    try:
        # Retrieve vegetarian users
        candidates = (
            db.query(User, UserProfile)
            .join(UserProfile, User.id == UserProfile.user_id)
            .filter(UserProfile.diet == "veg")
            .order_by(User.created_at.desc())
            .all()
        )

        # Find a user whose allergen list contains peanut
        match = next(
            (
                (user, profile)
                for user, profile in candidates
                if "peanut" in [
                    str(a).strip().lower()
                    for a in (profile.allergens or [])
                ]
            ),
            None,
        )

        if not match:
            print("No vegetarian test user with peanut restriction found.")
            return

        user, profile = match

        print("Testing with user:", user.email)
        print("Diet:", profile.diet)
        print("Allergens:", profile.allergens)

        # Test 1: Peanut-containing dish must be blocked
        print("\nTest 1: Peanut restriction")
        result1 = add_to_cart(
            db=db,
            user_id=user.id,
            dish_id="D0023",
            quantity=1,
        )
        print(result1)

        # Test 2: Non-vegetarian dish must be blocked
        print("\nTest 2: Vegetarian restriction")
        result2 = add_to_cart(
            db=db,
            user_id=user.id,
            dish_id="D0002",
            quantity=1,
        )
        print(result2)

        # Test 3: Suitable vegetarian dish should be accepted
        print("\nTest 3: Valid vegetarian dish")
        result3 = add_to_cart(
            db=db,
            user_id=user.id,
            dish_id="D0005",
            quantity=1,
        )
        print(result3)

    finally:
        db.close()


if __name__ == "__main__":
    main()
