import uuid
from sqlalchemy import UniqueConstraint
from sqlalchemy import DateTime
from sqlalchemy.sql import func
from sqlalchemy import (
    Column,
    String,
    Integer,
    Float,
    Boolean,
    ForeignKey,
    JSON
)

from app.database.connection import Base


class Restaurant(Base):
    __tablename__ = "restaurants"

    id = Column(String(10), primary_key=True, index=True)
    name = Column(String(150), nullable=False)
    city = Column(String(100), nullable=False, index=True)
    cuisine = Column(String(100), nullable=False)
    description = Column(String, nullable=True)

    lat = Column(Float, nullable=False)
    lng = Column(Float, nullable=False)

    rating = Column(Float, nullable=False)
    open_hours = Column(String(50), nullable=False)
    is_open = Column(Boolean, nullable=False, default=True)
    price_band = Column(Integer, nullable=False)


class Dish(Base):
    __tablename__ = "dishes"

    id = Column(String(10), primary_key=True, index=True)

    restaurant_id = Column(
        String(10),
        ForeignKey("restaurants.id"),
        nullable=False,
        index=True
    )

    name = Column(String(150), nullable=False)
    veg_type = Column(String(20), nullable=False, index=True)
    jain_friendly = Column(Boolean, nullable=False)

    spice_level = Column(Integer, nullable=False)
    allergens = Column(JSON, nullable=False, default=list)

    price = Column(Integer, nullable=False)
    prep_minutes = Column(Integer, nullable=False)
    rating = Column(Float, nullable=False)


class User(Base):
    __tablename__ = "users"

    id = Column(String(36), primary_key=True)
    name = Column(String(150), nullable=False)
    email = Column(
        String(255),
        unique=True,
        index=True,
        nullable=False
    )
    password_hash = Column(String(255), nullable=False)

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False
    )


class UserProfile(Base):
    __tablename__ = "user_profiles"

    user_id = Column(
        String(36),
        ForeignKey("users.id", ondelete="CASCADE"),
        primary_key=True
    )

    address = Column(String(500), nullable=True)
    diet = Column(String(20), nullable=False, default="veg")
    allergens = Column(JSON, nullable=False, default=list)
    city = Column(String(100), nullable=False)
    budget = Column(Integer, nullable=False, default=500)


class Cart(Base):
    __tablename__ = "carts"

    id = Column(
        String(36),
        primary_key=True,
        default=lambda: str(uuid.uuid4())
    )

    user_id = Column(
        String(36),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )

    restaurant_id = Column(
        String(10),
        ForeignKey("restaurants.id"),
        nullable=False
    )

    status = Column(
        String(20),
        nullable=False,
        default="active"
    )

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False
    )


class CartItem(Base):
    __tablename__ = "cart_items"

    __table_args__ = (
        UniqueConstraint(
            "cart_id",
            "dish_id",
            name="uq_cart_dish"
        ),
    )

    id = Column(
        String(36),
        primary_key=True,
        default=lambda: str(uuid.uuid4())
    )

    cart_id = Column(
        String(36),
        ForeignKey("carts.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )

    dish_id = Column(
        String(10),
        ForeignKey("dishes.id"),
        nullable=False
    )

    quantity = Column(Integer, nullable=False, default=1)

    unit_price = Column(Integer, nullable=False)
