"""Safe, repeatable, non-destructive database migration script.

Creates new tables (orders, order_items, order_confirmations, chat_messages),
adds missing columns (carts.updated_at), and adds indexes safely without
dropping, truncating, or altering existing dataset or user rows.

Rollback instructions (only if needed manually):
  DROP TABLE IF EXISTS chat_messages;
  DROP TABLE IF EXISTS order_items;
  DROP TABLE IF EXISTS orders;
  DROP TABLE IF EXISTS order_confirmations;
  DROP INDEX IF EXISTS uq_one_active_cart_per_user;
  ALTER TABLE carts DROP COLUMN IF EXISTS updated_at;
"""

from sqlalchemy import inspect, text

from app.database.connection import Base, engine
from app.database.models import (  # noqa: F401
    Cart,
    CartItem,
    ChatMessage,
    Dish,
    Order,
    OrderConfirmation,
    OrderItem,
    Restaurant,
    User,
    UserProfile,
)


def migrate() -> None:
    print("Running safe non-destructive database migration...")

    # 1. Create any tables that do not yet exist
    Base.metadata.create_all(bind=engine)

    inspector = inspect(engine)
    dialect = engine.dialect.name

    # 2. Ensure carts.updated_at exists on legacy schema
    if "carts" in inspector.get_table_names():
        cart_columns = {col["name"] for col in inspector.get_columns("carts")}
        if "updated_at" not in cart_columns:
            with engine.begin() as conn:
                if dialect == "postgresql":
                    conn.execute(
                        text(
                            "ALTER TABLE carts ADD COLUMN updated_at "
                            "TIMESTAMPTZ NOT NULL DEFAULT NOW()"
                        )
                    )
                else:
                    conn.execute(
                        text(
                            "ALTER TABLE carts ADD COLUMN updated_at "
                            "DATETIME DEFAULT CURRENT_TIMESTAMP"
                        )
                    )
            print("Added carts.updated_at column.")

        # 3. Ensure partial unique index for one active cart per user
        existing_indexes = {idx["name"] for idx in inspector.get_indexes("carts")}
        if "uq_one_active_cart_per_user" not in existing_indexes:
            with engine.begin() as conn:
                dupes = conn.execute(
                    text(
                        "SELECT user_id, COUNT(*) AS cnt FROM carts "
                        "WHERE status = 'active' GROUP BY user_id HAVING COUNT(*) > 1"
                    )
                ).fetchall()
                if dupes:
                    print(
                        "WARNING: Duplicate active carts found; skipping unique index creation:",
                        [row[0] for row in dupes],
                    )
                else:
                    conn.execute(
                        text(
                            "CREATE UNIQUE INDEX uq_one_active_cart_per_user "
                            "ON carts (user_id) WHERE status = 'active'"
                        )
                    )
                    print("Created index uq_one_active_cart_per_user.")

        # 4. Ensure index on carts.status
        existing_indexes = {idx["name"] for idx in inspector.get_indexes("carts")}
        if "ix_carts_status" not in existing_indexes:
            with engine.begin() as conn:
                conn.execute(
                    text("CREATE INDEX ix_carts_status ON carts (status)")
                )
            print("Created index ix_carts_status.")

    # 5. Ensure structured delivery-address columns exist on user_profiles
    if "user_profiles" in inspector.get_table_names():
        profile_columns = {
            col["name"] for col in inspector.get_columns("user_profiles")
        }
        new_profile_cols = [
            ("address_street", "VARCHAR(255)"),
            ("address_locality", "VARCHAR(255)"),
            ("address_state", "VARCHAR(100)"),
            ("address_pincode", "VARCHAR(20)"),
            ("address_lat", "DOUBLE PRECISION" if dialect == "postgresql" else "FLOAT"),
            ("address_lng", "DOUBLE PRECISION" if dialect == "postgresql" else "FLOAT"),
            ("google_place_id", "VARCHAR(255)"),
        ]
        with engine.begin() as conn:
            for col_name, col_type in new_profile_cols:
                if col_name not in profile_columns:
                    conn.execute(
                        text(
                            f"ALTER TABLE user_profiles ADD COLUMN {col_name} {col_type}"
                        )
                    )
                    print(f"Added user_profiles.{col_name} column.")

    final_tables = sorted(inspect(engine).get_table_names())
    print("Migration complete. Verified tables:", final_tables)


if __name__ == "__main__":
    migrate()
