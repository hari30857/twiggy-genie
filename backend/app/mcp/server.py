from app.services.menu_service import get_menu as get_menu_service
from mcp.server import MCPServer
from mcp.server.mcpserver import Context

from app.services.cart_service import add_to_cart as add_to_cart_service
from app.mcp.auth import get_authenticated_user_id
from app.database.connection import SessionLocal
from app.services.restaurant_service import (
    search_restaurants as search_restaurants_service,
)


# Create the Twiggy Genie MCP server
mcp = MCPServer(
    name="Twiggy Genie",
    instructions="Search restaurants and help users order food safely.",
)


@mcp.tool()
def search_restaurants(
    city: str,
    cuisine: str | None = None,
    only_open: bool = True,
    limit: int = 10,
) -> list[dict]:
    """
    Search restaurants by city and optional cuisine.
    Returns restaurant details and availability.
    """

    db = SessionLocal()

    try:
        return search_restaurants_service(
            db=db,
            city=city,
            cuisine=cuisine,
            only_open=only_open,
            limit=limit,
        )
    finally:
        db.close()


@mcp.tool()
def get_menu(
    restaurant_id: str,
    limit: int = 100,
) -> dict:
    """
    Retrieve dishes and menu details for a restaurant.
    """

    db = SessionLocal()

    try:
        return get_menu_service(
            db=db,
            restaurant_id=restaurant_id,
            limit=limit,
        )
    finally:
        db.close()


@mcp.tool()
def add_to_cart(
    dish_id: str,
    quantity: int = 1,
    ctx: Context = None,
) -> dict:
    """
    Add a dish to the authenticated user's cart.

    The user identity is obtained from the verified JWT,
    never from an AI-supplied user_id.
    """

    if ctx is None:
        return {
            "success": False,
            "error": "Authentication context is unavailable.",
        }

    try:
        user_id = get_authenticated_user_id(ctx)
    except ValueError as exc:
        return {
            "success": False,
            "error": str(exc),
        }

    from app.database.connection import SessionLocal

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
