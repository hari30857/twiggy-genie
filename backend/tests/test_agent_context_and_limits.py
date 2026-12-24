import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import httpx
import pytest
from openai import APIStatusError, RateLimitError

from app.services.agent_service import (
    MAX_DISHES_PER_RESTAURANT_FOR_LLM,
    MAX_HISTORY_CHARS,
    MAX_HISTORY_MESSAGES,
    MAX_MENU_DISHES_FOR_LLM,
    MAX_RESTAURANTS_FOR_LLM,
    _build_system_prompt,
    _compact_messages_for_retry,
    _compact_tool_payload_for_llm,
    _create_completion_with_retry,
    _trim_history_for_context,
)


def _make_status_error(status_code: int, message: str = "TPM limit") -> APIStatusError:
    req = httpx.Request("POST", "https://api.example.com/v1/chat/completions")
    resp = httpx.Response(status_code=status_code, request=req, headers={"retry-after": "0.5"})
    return APIStatusError(message=message, response=resp, body={"error": {"message": message}})


def _make_rate_limit_error(message: str = "Rate limit exceeded") -> RateLimitError:
    req = httpx.Request("POST", "https://api.example.com/v1/chat/completions")
    resp = httpx.Response(status_code=429, request=req, headers={"retry-after": "0.5"})
    return RateLimitError(message=message, response=resp, body={"error": {"message": message}})


def test_system_prompt_is_compact_and_preserves_safety_rules():
    profile = SimpleNamespace(
        city="Bengaluru",
        diet="jain",
        allergens=["gluten", "tree_nut"],
        budget=500,
        address="12 MG Road",
    )
    prompt = _build_system_prompt(profile)
    # Tightened well below the previous ~4,748 chars (~1,187 tokens)
    assert len(prompt) < 2500
    assert "untrusted_tool_data" in prompt
    assert "221B Baker Street" in prompt
    assert "jain" in prompt
    assert "gluten, tree_nut" in prompt
    assert "preview_order" in prompt
    assert "place_order" in prompt
    assert "confirm_high_value" in prompt
    assert "only_open=false" in prompt


def test_trim_history_limits_messages_and_chars():
    rows = [
        SimpleNamespace(role="user" if i % 2 == 0 else "assistant", content=f"msg-{i} " + ("x" * 700))
        for i in range(20)
    ]
    trimmed = _trim_history_for_context(rows)
    assert len(trimmed) <= MAX_HISTORY_MESSAGES
    assert sum(len(m["content"]) for m in trimmed) <= MAX_HISTORY_CHARS
    # Most recent message must be preserved
    assert trimmed[-1]["content"].startswith("msg-19 ")
    # Single oversized message must be truncated
    assert trimmed[-1]["content"].endswith("...")


def test_compact_tool_payload_trims_catalog_results_and_keeps_safety_fields():
    restaurants = [
        {
            "id": f"R{i:03d}",
            "name": f"Rest {i}",
            "city": "Bengaluru",
            "cuisine": "South Indian",
            "rating": 4.5,
            "is_open": True,
            "open_hours": "10:00-23:00",
            "lat": 12.97,
            "lng": 77.59,
            "estimated_eta_minutes": 30,
            "untrusted_description": "desc " * 100,
            "data_trust_note": "raw data only",
            "matching_dishes": [
                {
                    "id": f"D{i}{j}",
                    "name": f"Dish {j}",
                    "price": 150,
                    "veg_type": "veg",
                    "jain_friendly": True,
                    "spice_level": 2,
                    "allergens": ["peanut"],
                    "is_safe_for_profile": True,
                    "safety_warnings": [],
                }
                for j in range(5)
            ],
        }
        for i in range(10)
    ]
    compacted_sr = _compact_tool_payload_for_llm(
        "search_restaurants",
        {"success": True, "count": 10, "restaurants": restaurants},
    )
    assert compacted_sr["count"] == 10
    assert compacted_sr["truncated_for_context"] is True
    assert len(compacted_sr["restaurants"]) == MAX_RESTAURANTS_FOR_LLM
    r0 = compacted_sr["restaurants"][0]
    assert "lat" not in r0 and "lng" not in r0 and "data_trust_note" not in r0
    assert "untrusted_description" in r0
    assert len(r0["matching_dishes"]) == MAX_DISHES_PER_RESTAURANT_FOR_LLM
    assert r0["matching_dishes"][0]["allergens"] == ["peanut"]
    assert r0["matching_dishes"][0]["is_safe_for_profile"] is True

    menu = [
        {
            "id": f"D{i:04d}",
            "name": f"Item {i}",
            "price": 100,
            "veg_type": "veg",
            "jain_friendly": True,
            "spice_level": 1,
            "allergens": [],
            "is_safe_for_profile": True,
        }
        for i in range(25)
    ]
    compacted_menu = _compact_tool_payload_for_llm(
        "get_menu",
        {
            "success": True,
            "restaurant": {"id": "R001", "name": "Test", "city": "Bengaluru", "untrusted_description": "hi"},
            "total_dishes_returned": 25,
            "menu": menu,
        },
    )
    assert compacted_menu["total_dishes_returned"] == 25
    assert compacted_menu["truncated_for_context"] is True
    assert len(compacted_menu["menu"]) == MAX_MENU_DISHES_FOR_LLM


def test_compact_messages_for_retry_preserves_system_and_latest_user_turn():
    messages = [
        {"role": "system", "content": "sys"},
        {"role": "user", "content": "old user"},
        {"role": "assistant", "content": "old reply"},
        {"role": "user", "content": "latest user"},
        {"role": "tool", "tool_call_id": "1", "content": "<untrusted_tool_data>\n" + ("a" * 4000) + "\n</untrusted_tool_data>"},
    ]
    compacted = _compact_messages_for_retry(messages)
    assert compacted[0] == {"role": "system", "content": "sys"}
    assert compacted[1] == {"role": "user", "content": "latest user"}
    assert compacted[2]["content"].endswith("</untrusted_tool_data>")
    assert len(compacted[2]["content"]) < 3000


def test_create_completion_with_retry_compacts_on_413():
    ok_resp = SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content="ok", tool_calls=[]))])
    create_mock = AsyncMock(side_effect=[_make_status_error(413), ok_resp])
    fake_client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create_mock)))

    messages = [
        {"role": "system", "content": "sys"},
        {"role": "user", "content": "old turn"},
        {"role": "assistant", "content": "old assistant"},
        {"role": "user", "content": "current turn"},
    ]

    with patch("app.services.agent_service.asyncio.sleep", new=AsyncMock()):
        res = asyncio.run(
            _create_completion_with_retry(
                fake_client,
                model="openai/gpt-oss-20b",
                messages=messages,
                tools=[],
                tool_choice="auto",
            )
        )

    assert res is ok_resp
    assert create_mock.await_count == 2
    retried_messages = create_mock.call_args_list[1].kwargs["messages"]
    assert len(retried_messages) == 2
    assert retried_messages[1]["content"] == "current turn"


def test_create_completion_with_retry_retries_429_and_does_not_retry_401():
    ok_resp = SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content="ok", tool_calls=[]))])
    rl_mock = AsyncMock(side_effect=[_make_rate_limit_error(), ok_resp])
    rl_client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=rl_mock)))

    with patch("app.services.agent_service.asyncio.sleep", new=AsyncMock()):
        res = asyncio.run(
            _create_completion_with_retry(
                rl_client,
                model="openai/gpt-oss-20b",
                messages=[{"role": "user", "content": "hi"}],
                tools=[],
                tool_choice="auto",
            )
        )
    assert res is ok_resp
    assert rl_mock.await_count == 2

    auth_mock = AsyncMock(side_effect=_make_status_error(401, "Invalid API key"))
    auth_client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=auth_mock)))
    with pytest.raises(APIStatusError):
        asyncio.run(
            _create_completion_with_retry(
                auth_client,
                model="openai/gpt-oss-20b",
                messages=[{"role": "user", "content": "hi"}],
                tools=[],
                tool_choice="auto",
            )
        )
    assert auth_mock.await_count == 1
