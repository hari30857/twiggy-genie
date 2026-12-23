from mcp.server import MCPServer
from mcp.server.mcpserver import Context

from app.database.connection import SessionLocal
from app.mcp.auth import get_authenticated_user_id
from app.services.cart_service import (
    add_to_cart as add_to_cart_service,
    view_cart as view_cart_service,
)


def register_cart_tools(mcp: MCPServer) -> None:
    @mcp.tool()
    def add_to_cart(
        dish_id: str,
        quantity: int = 1,
        ctx: Context = None,
    ) -> dict:
        """Add a dish (by dish_id, e.g. D0001) to the authenticated user's cart.

        Backend enforces quantity (1-99), open restaurant status, user city
        match, dietary compatibility (veg/jain/eggetarian/nonveg), all seven
        allergen restrictions, and single-restaurant cart rules.
        """
        try:
            user_id = get_authenticated_user_id(ctx)
        except ValueError as exc:
            return {"success": False, "error": str(exc)}

        db = SessionLocal()
        try:
            return add_to_cart_service(
                db=db,
                user_id=user_id,
                dish_id=dish_id,
                quantity=quantity,
            )
        finally:
            db.close()

    @mcp.tool()
    def view_cart(ctx: Context = None) -> dict:
        """View the authenticated user's active cart, price breakdown, and ETA.

        Revalidates all items against the user's current diet, allergen, city,
        and restaurant availability restrictions.
        """
        try:
            user_id = get_authenticated_user_id(ctx)
        except ValueError as exc:
            return {"success": False, "error": str(exc)}

        db = SessionLocal()
        try:
            return view_cart_service(db=db, user_id=user_id)
        finally:
            db.close()
