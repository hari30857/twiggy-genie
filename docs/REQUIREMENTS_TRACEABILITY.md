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
| REQ-02 | Reliable env/config loading (`OPENAI_API_KEY`, `LLM_MODEL`, DB, JWT, ₹2,000 threshold) | `backend/app/config.py` | Stage 1 Done | Cross-CWD import check | Pending Stage 6 |
| REQ-03 | Signup, login, Argon2 hashing, JWT Bearer auth | `backend/app/routers/auth.py`, `backend/app/services/auth_service.py`, `backend/app/services/security.py` | Stage 1 Done | `test_auth_and_profile.py` | Pending Stage 6 |
| REQ-04 | `POST /api/eval/token` creating isolated user profile | `backend/app/routers/evaluation.py` | Stage 1 Done | `test_auth_and_profile.py` | Pending Stage 6 |
| REQ-05 | User profile GET/PUT with strict Pydantic validation & 404 | `backend/app/routers/profile.py`, `backend/app/schemas/user.py` | Stage 1 Done | `test_auth_and_profile.py` | Pending Stage 6 |
| REQ-06 | CORS configured for frontend origin | `backend/app/main.py` | Stage 1 Done | `test_auth_and_profile.py` | Pending Stage 6 |
| REQ-07 | DB models for Orders, OrderItems, OrderConfirmations, ChatMessages | `backend/app/database/models.py`, `backend/migrate_db.py` | Planned (Stage 2) | `test_orders_and_confirmations.py` | Pending |
| REQ-08 | Search & menu filtering (city, name, dish, cuisine, open, rating, price, diet, jain, allergens, spice, ETA) | `backend/app/services/restaurant_service.py`, `menu_service.py`, `geo_service.py` | Planned (Stage 2) | `test_search_and_menu.py` | Pending |
| REQ-09 | Cart CRUD (view, add, update qty, remove, clear), qty 1–99, single-restaurant rule | `backend/app/services/cart_service.py`, `backend/app/routers/cart.py` | Planned (Stage 2) | `test_cart_and_guardrails.py` | Pending |
| REQ-10 | Code-level diet (`veg`, `jain`, `eggetarian`, `nonveg`) & all 7 allergen blocks | `backend/app/services/cart_service.py`, `order_service.py` | Planned (Stage 2) | `test_cart_and_guardrails.py` | Pending |
| REQ-11 | Strict cross-city ordering block in backend | `backend/app/services/cart_service.py`, `order_service.py` | Planned (Stage 2) | `test_cart_and_guardrails.py` | Pending |
| REQ-12 | Closed restaurant (`is_open=false`) ordering block | `backend/app/services/cart_service.py`, `order_service.py` | Planned (Stage 2) | `test_cart_and_guardrails.py` | Pending |
| REQ-13 | Secure order preview + expiring single-use user/cart-hash `confirmation_id` | `backend/app/services/order_service.py` | Planned (Stage 2) | `test_orders_and_confirmations.py` | Pending |
| REQ-14 | High-value order (>₹2,000) separate second confirmation | `backend/app/services/order_service.py`, `agent_service.py` | Planned (Stage 2–4) | `test_orders_and_confirmations.py` | Pending |
| REQ-15 | Deterministic order lifecycle (`PLACED→ACCEPTED→PREPARING→OUT_FOR_DELIVERY→DELIVERED`, `CANCELLED`) | `backend/app/services/order_service.py`, `backend/app/routers/orders.py` | Planned (Stage 2) | `test_orders_and_confirmations.py` | Pending |
| REQ-16 | Stateless Streamable HTTP `/mcp` with **exact 8 tools** & transport-level Bearer auth | `backend/app/mcp/server.py`, `backend/app/mcp/tools/`, `backend/app/mcp/token_verifier.py` | Planned (Stage 3) | `test_mcp_server.py` | Pending |
| REQ-17 | Prompt-injection defense across all 8 poisoned restaurants | `backend/app/services/restaurant_service.py`, `agent_service.py` | Planned (Stage 3–4) | `test_prompt_injections.py` | Pending |
| REQ-18 | Genie AI Agent using OpenAI API + authenticated `/mcp` + live tool traces | `backend/app/services/agent_service.py`, `backend/app/routers/chat.py` | Planned (Stage 4) | `evaluations/run_eval.py` | Pending |
| REQ-19 | Complete Next.js frontend (landing, auth, profile, chat+trace, explorer, cart, confirm, tracking) | `frontend/app/**`, `frontend/components/**`, `frontend/lib/**` | Planned (Stage 5) | `npm run lint` + `npm run build` | Pending |
| REQ-20 | Comprehensive pytest suite & M6 eval harness (≥25 / 40 intents) | `backend/tests/**`, `evaluations/run_eval.py` | Planned (Stage 6) | `pytest` + `run_eval.py` | Pending |
| REQ-21 | Submission docs, `.env.example`, demo & deploy notes, clean Git history | `README.md`, `docs/**` | Planned (Stage 7) | Final verification audit | Pending |
