import asyncio
import os

import httpx2
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client

EXPECTED_TOOLS = {
    "search_restaurants",
    "get_menu",
    "add_to_cart",
    "view_cart",
    "preview_order",
    "place_order",
    "track_order",
    "cancel_order",
}


async def main() -> None:
    url = os.getenv("MCP_SERVER_URL", "http://127.0.0.1:8000/mcp")
    token = os.getenv("TWIGGY_BEARER_TOKEN")
    if not token:
        raise SystemExit(
            "Set TWIGGY_BEARER_TOKEN in your environment (never hardcode tokens)."
        )

    headers = {"Authorization": f"Bearer {token}"}
    async with httpx2.AsyncClient(headers=headers, timeout=30.0) as http_client:
        async with streamable_http_client(
            url, http_client=http_client
        ) as (read_stream, write_stream):
            async with ClientSession(read_stream, write_stream) as session:
                await session.initialize()
                tools_result = await session.list_tools()
                names = {tool.name for tool in tools_result.tools}
                print("MCP connection successful! Tools:", sorted(names))
                assert names == EXPECTED_TOOLS, (
                    f"Tool mismatch! Expected {sorted(EXPECTED_TOOLS)}, got {sorted(names)}"
                )
                print("Verified EXACTLY 8 required MCP tools.")


if __name__ == "__main__":
    asyncio.run(main())
