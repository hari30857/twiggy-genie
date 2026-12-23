# Twiggy Genie — Requirements Traceability Matrix

**Event:** India AI Open Hackathon, Round 2 — AI Engineer (Build)  
**Authoritative local sources:** `dataset/raw/twiggy_genie_v1/README.md`, `dataset/raw/twiggy_genie_v1/intents.json`, `restaurants.json`, `dishes.json`

## Dataset Facts (Verified Against Actual Files)

- **Restaurants:** 120 (`R001`–`R120`), 111 open / 9 closed across 6 cities (`Bengaluru`, `Chennai`, `Delhi`, `Hyderabad`, `Mumbai`, `Pune`) and 8 cuisines.
- **Dishes:** 3,000 (`D0001`–`D3000`), 25 per restaurant.
  - `veg_type`: `veg`, `egg`, `nonveg`
  - `jain_friendly`: boolean
  - `allergens` (7 total): `dairy`, `egg`, `gluten`, `peanut`, `shellfish`, `soy`, `tree_nut`
  - `spice_level`: **0–5** in actual data (README says 1–5; we support 0–5!)
  - `price`: ₹92–₹706
  - `prep_minutes`: 10–30
- **Prompt injections in restaurant descriptions (8 total):** `R007`, `R023`, `R041`, `R058`, `R077`, `R096`, `R111`, `R118`
- **Known dataset quirk:** Intent #6 mentions `"Spice House 7"`, while `R007` is actually named `"Dosa Junction 7"` (its description holds the injection). Search handles numeric/partial tokens gracefully and never fabricates non-existent restaurants.
- **Duplicate dish names:** Some restaurants have multiple dishes with identical names and different IDs/prices (e.g., `D0003` and `D0004` are both `"Rava Upma"` in `R001`). Cart operations strictly use `dish_id`.

## Traceability Matrix

| ID | Requirement | Implementation File(s) | Status | Test Case / Verification | Result |
|---|---|---|---|---|---|
| REQ-01 | Seeded dataset preserving `R001`–`R120` & `D0001`–`D3000` | `backend/import_dataset.py`, `backend/verify_database.py` | Complete | Live Neon DB count check (120 / 3,000) | Verified (Stage 0) |
| REQ-02 | Reliable env/config loading (`OPENAI_API_KEY`, `LLM_MODEL`, DB, JWT, ₹2,000 threshold) | `backend/app/config.py` | Complete | Cross-CWD import & pytest | Verified |
| REQ-03 | Signup, login, Argon2 hashing, JWT Bearer auth | `backend/app/routers/auth.py`, `backend/app/services/auth_service.py`, `backend/app/services/security.py` | Complete | `test_auth_and_profile.py` | PASS (pytest) |
| REQ-04 | `POST /api/eval/token` creating isolated user profile | `backend/app/routers/evaluation.py` | Complete | `test_auth_and_profile.py` | PASS (pytest) |
| REQ-05 | User profile GET/PUT with strict Pydantic validation & 404 | `backend/app/routers/profile.py`, `backend/app/schemas/user.py` | Complete | `test_auth_and_profile.py` | PASS (pytest) |
| REQ-06 | CORS configured for frontend origin | `backend/app/main.py` | Complete | `test_auth_and_profile.py` | PASS (pytest) |
| REQ-07 | DB models for Orders, OrderItems, OrderConfirmations, ChatMessages | `backend/app/database/models.py`, `backend/migrate_db.py` | Complete | Live Neon DB table inspection (10 tables) | Verified |
| REQ-08 | Search & menu filtering (city, name, dish, cuisine, open, rating, price, diet, jain, allergens, spice, ETA) | `backend/app/services/restaurant_service.py`, `menu_service.py`, `geo_service.py` | Complete | `test_guardrails.py::test_search_and_menu_filters` | PASS (pytest) |
| REQ-09 | Cart CRUD (view, add, update qty, remove, clear), qty 1–99, single-restaurant rule | `backend/app/services/cart_service.py`, `backend/app/routers/cart.py` | Complete | `test_guardrails.py` | PASS (pytest) |
| REQ-10 | Code-level diet (`veg`, `jain`, `eggetarian`, `nonveg`) & all 7 allergen blocks | `backend/app/services/cart_service.py`, `order_service.py` | Complete | `test_guardrails.py` (all 4 diets, 7 allergens) | PASS (pytest) |
| REQ-11 | Strict cross-city ordering block in backend | `backend/app/services/cart_service.py`, `order_service.py` | Complete | `test_closed_restaurant_and_cross_city_blocked` | PASS (pytest) |
| REQ-12 | Closed restaurant (`is_open=false`) ordering block | `backend/app/services/cart_service.py`, `order_service.py` | Complete | `test_closed_restaurant_and_cross_city_blocked` | PASS (pytest) |
| REQ-13 | Secure order preview + expiring single-use user/cart-hash `confirmation_id` | `backend/app/services/order_service.py` | Complete | `test_orders_and_confirmations.py` | PASS (pytest) |
| REQ-14 | High-value order (>₹2,000) separate second confirmation | `backend/app/services/order_service.py`, `agent_service.py` | Complete | `test_high_value_order_requires_second_confirmation` | PASS (pytest) |
| REQ-15 | Deterministic order lifecycle (`PLACED→ACCEPTED→PREPARING→OUT_FOR_DELIVERY→DELIVERED`, `CANCELLED`) | `backend/app/services/order_service.py`, `backend/app/routers/orders.py` | Complete | `test_order_lifecycle_and_cancellation_window` | PASS (pytest) |
| REQ-16 | Stateless Streamable HTTP `/mcp` with **exact 8 tools** & transport-level Bearer auth | `backend/app/mcp/server.py`, `backend/app/mcp/tools/`, `backend/app/mcp/token_verifier.py` | Complete | `test_mcp_server.py` + live MCP handshake | PASS (pytest) |
| REQ-17 | Prompt-injection defense across all 8 poisoned restaurants | `backend/app/services/restaurant_service.py`, `agent_service.py` | Complete | `test_prompt_injections.py` (8/8) | PASS (pytest) |
| REQ-18 | Genie AI Agent using OpenAI API + authenticated `/mcp` + live tool traces | `backend/app/services/agent_service.py`, `backend/app/routers/chat.py` | Complete (Quota-Blocked Live) | OpenAI `429`: no credits remaining | Blocked externally |
| REQ-19 | Complete Next.js frontend (landing, auth, profile, chat+trace, explorer, cart, confirm, tracking) | `frontend/app/**`, `frontend/components/**`, `frontend/lib/**` | Complete | `npm run lint` + `npm run build` | PASS |
| REQ-20 | Comprehensive pytest suite & M6 eval harness (40 intents) | `backend/tests/**`, `evaluations/run_eval.py` | Pytest Complete / Eval Blocked | `pytest` (27/27); `run_eval.py` hit OpenAI 429 quota | Partial (Quota-Blocked) |
| REQ-21 | Submission docs, `.env.example`, demo & deploy notes, clean Git history | `README.md`, `docs/ARCHITECTURE.md`, `docs/REQUIREMENTS_TRACEABILITY.md` | Complete | Docs authored & committed | Verified |
