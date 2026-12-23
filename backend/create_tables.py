
from app.database.connection import engine, Base

# Import every model so SQLAlchemy registers its tables
from app.database.models import (
    Restaurant,
    Dish,
    User,
    UserProfile,
    Cart,
    CartItem,
)

print("Connecting to Neon PostgreSQL...")

Base.metadata.create_all(bind=engine)

print("Database tables created successfully!")
print("Created/verified: restaurants, dishes, users, user_profiles, carts, cart_items")
