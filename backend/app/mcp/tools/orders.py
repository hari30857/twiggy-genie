from mcp.server import MCPServer
from mcp.server.mcpserver import Context

from app.database.connection import SessionLocal
from app.mcp.auth import get_authenticated_user_id
from app.services.order_service import (
    cancel_order as cancel_order_service,
    place_order as place_order_service,
    preview_order as preview_order_service,
    track_order as track_order_service,
)


def register_order_tools(mcp: MCPServer) -> None:
    @mcp.tool()
    def preview_order(
        delivery_address: str | None = None,
        ctx: Context = None,
    ) -> dict:
        """Validate the cart and generate a single-use expiring confirmation_id.

        Returns itemized subtotal, delivery fee, taxes, total amount, ETA, and
        whether a second explicit confirmation is required (total > INR 2000).
        Always call this and ask the user for explicit confirmation before
        calling place_order.
        """
        try:
            user_id = get_authenticated_user_id(ctx)
        except ValueError as exc:
            return {"success": False, "error": str(exc)}

        db = SessionLocal()
        try:
            return preview_order_service(
                db=db,
                user_id=user_id,
                delivery_address=delivery_address,
            )
        finally:
            db.close()

    @mcp.tool()
    def place_order(
        confirmation_id: str,
        confirm_high_value: bool = False,
        ctx: Context = None,
    ) -> dict:
        """Place an order using a valid, unused confirmation_id from preview_order.

        Verifies confirmation ownership, expiry, single-use status, cart hash
        integrity, open restaurant status, city match, and safety revalidation.
        For orders exceeding INR 2000, confirm_high_value must be true after
        obtaining a separate second explicit confirmation from the user.
        """
        try:
            user_id = get_authenticated_user_id(ctx)
        except ValueError as exc:
            return {"success": False, "error": str(exc)}

        db = SessionLocal()
        try:
            return place_order_service(
                db=db,
                user_id=user_id,
                confirmation_id=confirmation_id,
                confirm_high_value=confirm_high_value,
            )
        finally:
            db.close()

    @mcp.tool()
    def track_order(
        order_id: str,
        ctx: Context = None,
    ) -> dict:
        """Track the live deterministic status and ETA of an authenticated user's order."""
        try:
            user_id = get_authenticated_user_id(ctx)
        except ValueError as exc:
            return {"success": False, "error": str(exc)}

        db = SessionLocal()
        try:
            return track_order_service(
                db=db,
                user_id=user_id,
                order_id=order_id,
            )
        finally:
            db.close()

    @mcp.tool()
    def cancel_order(
        order_id: str,
        reason: str | None = None,
        ctx: Context = None,
    ) -> dict:
        """Cancel an order belonging to the authenticated user if still eligible.

        Orders can only be cancelled during PLACED or ACCEPTED stages, before
        kitchen preparation begins (PREPARING).
        """
        try:
            user_id = get_authenticated_user_id(ctx)
        except ValueError as exc:
            return {"success": False, "error": str(exc)}

        db = SessionLocal()
        try:
            return cancel_order_service(
                db=db,
                user_id=user_id,
                order_id=order_id,
                reason=reason,
            )
        finally:
            db.close()
