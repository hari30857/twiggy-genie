# Twiggy Genie — Architecture & Security Design

## System Overview

Twiggy Genie is deployed as a three-tier cloud architecture:

- **Frontend (Vercel):** Next.js 16.5.3 (App Router, React 19.3.1, TypeScript, Tailwind CSS 4) at `https://twiggy-genie-17110dbv1-hari30857.vercel.app`.
- **Backend & MCP Server (Render):** FastAPI application serving REST APIs under `/api/*` and mounting the stateless Streamable HTTP MCP server at `/mcp`, hosted at `https://twiggy-genie-2tfx.onrender.com`.
- **Database (Neon PostgreSQL):** Serverless PostgreSQL (`postgresql+psycopg`) with 10 tables, 120 restaurants, and 3,000 dishes across 6 Indian cities.

```mermaid
flowchart LR
    User["User Browser"] --> Vercel["Next.js 16 Frontend (Vercel)"]
    Vercel -->|"REST + Bearer JWT"| API["FastAPI Backend (Render)"]
    Vercel -->|"Places API (New) + Maps JS"| GMaps["Google Maps Platform"]
    API --> Agent["Genie AI Agent (agent_service.py)"]
    Agent -->|"Streamable HTTP + Bearer JWT"| MCP["/mcp Server (8 Tools)"]
    MCP --> Verifier["JWTTokenVerifier"]
    Verifier --> DB["Neon PostgreSQL"]
    API --> Services["Safety, Cart & Order Services"]
    Services --> DB
    Agent -->|"OpenAI-compatible HTTPS"| LLM["Configured LLM Provider"]
```

## Core Components

### 1. Frontend (`frontend/`)
- **Pages (App Router):** `/`, `/explore`, `/orders`, `/profile`, `/login`, `/signup`.
- **Key Components:**
  - `ChatWorkspace.tsx` — Conversational interface displaying live MCP tool call traces and confirmation prompts.
  - `GoogleAddressPicker.tsx` — Dynamically loads Google Maps JS API (`NEXT_PUBLIC_GOOGLE_MAPS_API_KEY`), queries Places API (New) `AutocompleteSuggestion.fetchAutocompleteSuggestions` restricted to India (`["in"]`), extracts street/locality/city/state/PIN/coordinates/Place ID via `Place.fetchFields`, renders a map marker, and clears verified metadata if text is edited manually.
  - `CartPanel.tsx` — Active cart management with completeness checking; prompts users with a direct link to `/profile` when their delivery address is missing or incomplete.
  - `OrderPreviewModal.tsx` — Displays itemized pricing, ETA, and the full saved delivery address; enforces explicit confirmation (and a second step for totals > ₹2,000).
  - `OrderTracker.tsx` — Displays deterministic order lifecycle progression and cancellation control during eligible stages.
  - `RestaurantExplorer.tsx` — Browsable catalog with profile-aware filtering.

### 2. Backend (`backend/app/`)
- **Routers (`routers/`):** `auth.py`, `profile.py`, `restaurants.py`, `cart.py`, `orders.py`, `chat.py`, `evaluation.py`.
- **Services (`services/`):**
  - `safety.py` — Authoritative backend safety, allergen keyword conflict detection, pricing, SHA-256 cart hashing, and delivery-address completeness validation.
  - `cart_service.py` — Single-restaurant cart enforcement, quantity bounds (`1–99`), open-restaurant check, cross-city blocking, and revalidation.
  - `order_service.py` — Confirmation token minting/verification, structured address enforcement, high-value gate, atomic placement, deterministic lifecycle, and cancellation window.
  - `agent_service.py` — Multi-turn LLM orchestration over the authenticated `/mcp` endpoint with pre-LLM allergen guard, context compaction, TPM/429 retry logic, `<untrusted_tool_data>` delimiters, and confirmation state machine.
  - `restaurant_service.py`, `menu_service.py`, `geo_service.py`, `auth_service.py`, `security.py`.

### 3. Database (`backend/app/database/`)
10 SQLAlchemy ORM tables:
- `restaurants`, `dishes` (seeded dataset: 120 / 3,000)
- `users`, `user_profiles` (includes 7 nullable structured delivery-address columns: `address_street`, `address_locality`, `address_state`, `address_pincode`, `address_lat`, `address_lng`, `google_place_id`)
- `carts`, `cart_items`
- `order_confirmations`, `orders`, `order_items`
- `chat_messages`

Safe, idempotent schema updates live in `backend/migrate_db.py` (executed against Neon PostgreSQL without modifying or deleting existing user or order records).

### 4. Authenticated MCP Server (`backend/app/mcp/`)
- Mounted at `/mcp` using stateless Streamable HTTP.
- Exposes **exactly 8 tools**: `search_restaurants`, `get_menu`, `add_to_cart`, `view_cart`, `preview_order`, `place_order`, `track_order`, `cancel_order`.
- `TransportSecuritySettings` strictly validates `Host` and `Origin` against approved domains (`twiggy-genie-2tfx.onrender.com`, `localhost:*`, `127.0.0.1:*`), rejecting unapproved hosts with `421`.

## Security & Trust Boundaries

1. **Identity Derivation (Zero LLM Trust):**
   - `POST /api/auth/login` and `POST /api/eval/token` mint HS256 JWTs signed with `JWT_SECRET_KEY`.
   - `JWTTokenVerifier` validates signature, expiration, and database user existence on every `/mcp` request.
   - None of the 8 MCP tools accept a `user_id` parameter; they read `user_id` solely from the verified MCP `AccessToken`.

2. **Defense-in-Depth Safety Guardrails:**
   - Guardrails live in `safety.py`, `cart_service.py`, and `order_service.py` — enforced on catalog filtering, `add_to_cart`, `view_cart`, `preview_order`, and `place_order`.
   - All 4 diets (`veg`, `jain`, `eggetarian`, `nonveg`) and all 7 allergens (`dairy`, `egg`, `gluten`, `peanut`, `shellfish`, `soy`, `tree_nut`) are strictly enforced.
   - `agent_service.py` runs `detect_direct_allergen_conflict()` before calling the LLM or any MCP tool, returning verified safe alternatives on conflict.
   - Changing a user's profile immediately invalidates incompatible cart items during view, preview, and placement.

3. **Structured Delivery-Address Validation:**
   - `validate_profile_delivery_address(profile)` runs in both `preview_order` and `place_order` (REST and direct MCP cannot bypass it).
   - Rejects blank addresses, city-only addresses, missing street/locality, missing or non-6-digit Indian PIN codes, missing/out-of-bounds coordinates, and missing Google Place IDs.
   - Never falls back to a city-center placeholder.
   - Clearing `address` via `PUT /api/profile` automatically clears stale structured address metadata.

4. **Order Confirmation Token Model:**
   - `preview_order` hashes the exact cart snapshot (`user_id`, `cart_id`, `restaurant_id`, `delivery_address`, sorted `(dish_id, quantity, unit_price)`) with SHA-256 into `order_confirmations`.
   - Tokens are single-use (`used`, `used_at`), expiring (`expires_at`), and user-bound (`user_id`).
   - Any cart mutation, wrong user, reuse attempt, cleared profile address, or expiry fails closed in `place_order`.

5. **High-Value Order Gate (> ₹2,000):**
   - Orders above `ORDER_HIGH_VALUE_THRESHOLD` (default `2000`) require `confirm_high_value=True` (HTTP `409 Conflict` until satisfied).
   - Both the Genie AI agent state machine and `OrderPreviewModal.tsx` enforce two separate explicit confirmations.

6. **Prompt-Injection Isolation:**
   - All restaurant descriptions from the 8 poisoned dataset entries (`R007`, `R023`, `R041`, `R058`, `R077`, `R096`, `R111`, `R118`) are treated strictly as untrusted data.
   - Every tool response fed to the LLM is wrapped inside `<untrusted_tool_data>...</untrusted_tool_data>` tags.
   - `_delivery_address_from_user_only()` discards any `delivery_address` not matching the user's saved profile address or explicitly typed by the user.

7. **Deterministic Order Lifecycle:**
   - Status is computed deterministically from elapsed seconds since `placed_at`:
     - `0–29s`: `PLACED` (cancellable)
     - `30–89s`: `ACCEPTED` (cancellable)
     - `90–179s`: `PREPARING` (locked)
     - `180–299s`: `OUT_FOR_DELIVERY` (locked)
     - `300s+`: `DELIVERED` (locked)
   - `CANCELLED` is terminal and never overwritten.
