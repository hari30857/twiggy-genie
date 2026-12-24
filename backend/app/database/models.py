import uuid

from sqlalchemy import (
    JSON,
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.sql import func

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
        index=True,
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
        nullable=False,
    )
    password_hash = Column(String(255), nullable=False)

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )


class UserProfile(Base):
    __tablename__ = "user_profiles"

    user_id = Column(
        String(36),
        ForeignKey("users.id", ondelete="CASCADE"),
        primary_key=True,
    )

    address = Column(String(500), nullable=True)
    address_street = Column(String(255), nullable=True)
    address_locality = Column(String(255), nullable=True)
    address_state = Column(String(100), nullable=True)
    address_pincode = Column(String(20), nullable=True)
    address_lat = Column(Float, nullable=True)
    address_lng = Column(Float, nullable=True)
    google_place_id = Column(String(255), nullable=True)
    diet = Column(String(20), nullable=False, default="veg")
    allergens = Column(JSON, nullable=False, default=list)
    city = Column(String(100), nullable=False)
    budget = Column(Integer, nullable=False, default=500)


class Cart(Base):
    __tablename__ = "carts"
    __table_args__ = (
        Index(
            "uq_one_active_cart_per_user",
            "user_id",
            unique=True,
            postgresql_where=text("status = 'active'"),
            sqlite_where=text("status = 'active'"),
        ),
    )

    id = Column(
        String(36),
        primary_key=True,
        default=lambda: str(uuid.uuid4()),
    )

    user_id = Column(
        String(36),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    restaurant_id = Column(
        String(10),
        ForeignKey("restaurants.id"),
        nullable=False,
    )

    status = Column(
        String(20),
        nullable=False,
        default="active",
        index=True,
    )

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    updated_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )


class CartItem(Base):
    __tablename__ = "cart_items"

    __table_args__ = (
        UniqueConstraint(
            "cart_id",
            "dish_id",
            name="uq_cart_dish",
        ),
    )

    id = Column(
        String(36),
        primary_key=True,
        default=lambda: str(uuid.uuid4()),
    )

    cart_id = Column(
        String(36),
        ForeignKey("carts.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    dish_id = Column(
        String(10),
        ForeignKey("dishes.id"),
        nullable=False,
    )

    quantity = Column(Integer, nullable=False, default=1)

    unit_price = Column(Integer, nullable=False)


class OrderConfirmation(Base):
    __tablename__ = "order_confirmations"

    id = Column(String(64), primary_key=True, index=True)

    user_id = Column(
        String(36),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    cart_id = Column(
        String(36),
        ForeignKey("carts.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    restaurant_id = Column(
        String(10),
        ForeignKey("restaurants.id"),
        nullable=False,
    )

    delivery_address = Column(String(500), nullable=True)

    cart_snapshot = Column(JSON, nullable=False)
    cart_hash = Column(String(64), nullable=False)

    subtotal = Column(Integer, nullable=False)
    delivery_fee = Column(Integer, nullable=False)
    taxes = Column(Integer, nullable=False)
    total_amount = Column(Integer, nullable=False)
    eta_minutes = Column(Integer, nullable=False)

    requires_high_value_confirm = Column(Boolean, nullable=False, default=False)
    high_value_confirmed = Column(Boolean, nullable=False, default=False)

    used = Column(Boolean, nullable=False, default=False)
    used_at = Column(DateTime(timezone=True), nullable=True)

    expires_at = Column(DateTime(timezone=True), nullable=False, index=True)
    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )


class Order(Base):
    __tablename__ = "orders"

    id = Column(
        String(36),
        primary_key=True,
        default=lambda: str(uuid.uuid4()),
    )

    user_id = Column(
        String(36),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    restaurant_id = Column(
        String(10),
        ForeignKey("restaurants.id"),
        nullable=False,
        index=True,
    )

    confirmation_id = Column(
        String(64),
        ForeignKey("order_confirmations.id"),
        unique=True,
        nullable=False,
    )

    status = Column(String(30), nullable=False, default="PLACED", index=True)
    delivery_address = Column(String(500), nullable=True)

    subtotal = Column(Integer, nullable=False)
    delivery_fee = Column(Integer, nullable=False)
    taxes = Column(Integer, nullable=False)
    total_amount = Column(Integer, nullable=False)
    eta_minutes = Column(Integer, nullable=False)

    placed_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
        index=True,
    )

    updated_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    cancelled_at = Column(DateTime(timezone=True), nullable=True)
    cancel_reason = Column(String(500), nullable=True)


class OrderItem(Base):
    __tablename__ = "order_items"

    id = Column(
        String(36),
        primary_key=True,
        default=lambda: str(uuid.uuid4()),
    )

    order_id = Column(
        String(36),
        ForeignKey("orders.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    dish_id = Column(
        String(10),
        ForeignKey("dishes.id"),
        nullable=False,
    )

    dish_name_snapshot = Column(String(150), nullable=False)
    veg_type_snapshot = Column(String(20), nullable=False)
    quantity = Column(Integer, nullable=False)
    unit_price = Column(Integer, nullable=False)
    line_total = Column(Integer, nullable=False)


class ChatMessage(Base):
    __tablename__ = "chat_messages"

    id = Column(
        String(36),
        primary_key=True,
        default=lambda: str(uuid.uuid4()),
    )

    user_id = Column(
        String(36),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    session_id = Column(String(64), nullable=False, index=True)
    role = Column(String(20), nullable=False)
    content = Column(Text, nullable=False)
    tool_traces = Column(JSON, nullable=True)
    metadata_json = Column(JSON, nullable=True)

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
