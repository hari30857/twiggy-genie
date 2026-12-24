import json

import httpx2
import pytest
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client

from app.main import app
from app.mcp.server import transport_security
from tests.conftest import make_eval_token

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


def test_mcp_rejects_unauthenticated_and_invalid_tokens(client):
    r1 = client.post("/mcp", json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"})
    assert r1.status_code == 401

    r2 = client.post(
        "/mcp",
        headers={"Authorization": "Bearer not-a-real-jwt"},
        json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"},
    )
    assert r2.status_code == 401


@pytest.mark.anyio
async def test_mcp_exact_eight_tools_and_full_order_isolation(client, test_engine_and_session):
    tok_a = make_eval_token(client, diet="veg", allergens=["peanut"], city="Bengaluru", budget=1000)
    tok_b = make_eval_token(client, diet="nonveg", allergens=[], city="Bengaluru", budget=1000)

    async with httpx2.AsyncClient(
        transport=httpx2.ASGITransport(app=app),
        base_url="http://127.0.0.1:8000",
        headers={"Authorization": f"Bearer {tok_a}"},
    ) as http_a:
        async with streamable_http_client(
            "http://127.0.0.1:8000/mcp", http_client=http_a
        ) as (r_a, w_a):
            async with ClientSession(r_a, w_a) as session_a:
                await session_a.initialize()
                tools_resp = await session_a.list_tools()
                names = {t.name for t in tools_resp.tools}
                assert names == EXPECTED_TOOLS
                assert len(tools_resp.tools) == 8

                for t in tools_resp.tools:
                    props = set((t.input_schema or {}).get("properties", {}).keys())
                    assert "user_id" not in props
                    assert "ctx" not in props

                # search_restaurants
                sr = await session_a.call_tool("search_restaurants", {"city": "Bengaluru", "limit": 5})
                assert "restaurants" in json.dumps(sr.content[0].text if sr.content else "")

                # get_menu on R001
                gm = await session_a.call_tool("get_menu", {"restaurant_id": "R001"})
                gm_data = json.loads(gm.content[0].text)
                assert gm_data["success"] is True
                assert gm_data["restaurant"]["id"] == "R001"

                # add peanut dish D0023 must be blocked for user A
                blocked = await session_a.call_tool("add_to_cart", {"dish_id": "D0023", "quantity": 1})
                assert json.loads(blocked.content[0].text)["success"] is False

                # add safe veg dish D0001 succeeds
                added = await session_a.call_tool("add_to_cart", {"dish_id": "D0001", "quantity": 1})
                assert json.loads(added.content[0].text)["success"] is True

                # view_cart
                vc = await session_a.call_tool("view_cart", {})
                assert json.loads(vc.content[0].text)["total_items"] == 1

                # preview_order -> place_order -> track_order -> cancel_order
                prev = json.loads((await session_a.call_tool("preview_order", {})).content[0].text)
                assert prev["success"] is True
                cid = prev["confirmation_id"]

                placed = json.loads(
                    (await session_a.call_tool("place_order", {"confirmation_id": cid})).content[0].text
                )
                assert placed["success"] is True
                oid = placed["order_id"]

                tracked = json.loads(
                    (await session_a.call_tool("track_order", {"order_id": oid})).content[0].text
                )
                assert tracked["success"] is True and tracked["status"] == "PLACED"

                # User B CANNOT track or cancel User A's order!
                async with httpx2.AsyncClient(
                    transport=httpx2.ASGITransport(app=app),
                    base_url="http://127.0.0.1:8000",
                    headers={"Authorization": f"Bearer {tok_b}"},
                ) as http_b:
                    async with streamable_http_client(
                        "http://127.0.0.1:8000/mcp", http_client=http_b
                    ) as (r_b, w_b):
                        async with ClientSession(r_b, w_b) as session_b:
                            await session_b.initialize()
                            vc_b = json.loads((await session_b.call_tool("view_cart", {})).content[0].text)
                            assert vc_b["empty"] is True
                            tr_b = json.loads(
                                (await session_b.call_tool("track_order", {"order_id": oid})).content[0].text
                            )
                            assert tr_b["success"] is False

                cancelled = json.loads(
                    (await session_a.call_tool("cancel_order", {"order_id": oid, "reason": "test"})).content[0].text
                )
                assert cancelled["success"] is True and cancelled["status"] == "CANCELLED"


def test_mcp_transport_security_settings_strict():
    assert transport_security.enable_dns_rebinding_protection is True
    assert transport_security.validate_host is True
    assert transport_security.validate_origin is True
    assert "*" not in transport_security.allowed_hosts
    assert "twiggy-genie-2tfx.onrender.com" in transport_security.allowed_hosts
    assert "127.0.0.1:*" in transport_security.allowed_hosts
    assert "localhost:*" in transport_security.allowed_hosts


def test_mcp_accepts_render_host_and_rejects_unapproved_host(client):
    tok = make_eval_token(client, diet="veg", allergens=[], city="Bengaluru", budget=500)
    payload = {"jsonrpc": "2.0", "id": 1, "method": "tools/list"}

    # Render hostname WITHOUT Bearer JWT must still be rejected with 401 (auth preserved)
    unauth = client.post(
        "/mcp",
        headers={"Host": "twiggy-genie-2tfx.onrender.com"},
        json=payload,
    )
    assert unauth.status_code == 401

    # Render hostname WITH valid Bearer JWT is accepted (not 421)
    render_resp = client.post(
        "/mcp",
        headers={
            "Host": "twiggy-genie-2tfx.onrender.com",
            "Authorization": f"Bearer {tok}",
            "Accept": "application/json, text/event-stream",
        },
        json=payload,
    )
    assert render_resp.status_code == 200
    assert {t["name"] for t in render_resp.json()["result"]["tools"]} == EXPECTED_TOOLS

    # Localhost development hostname WITH valid Bearer JWT is accepted
    local_resp = client.post(
        "/mcp",
        headers={
            "Host": "localhost:8000",
            "Authorization": f"Bearer {tok}",
            "Accept": "application/json, text/event-stream",
        },
        json=payload,
    )
    assert local_resp.status_code == 200

    # Unapproved hostname WITH valid Bearer JWT MUST be rejected with 421
    evil_resp = client.post(
        "/mcp",
        headers={
            "Host": "evil.example.com",
            "Authorization": f"Bearer {tok}",
            "Accept": "application/json, text/event-stream",
        },
        json=payload,
    )
    assert evil_resp.status_code == 421
