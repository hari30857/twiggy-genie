# Twiggy Genie — AI-Powered Food Ordering Platform (India AI Open Hackathon, Round 2)

Twiggy Genie is a full-stack, safety-first AI food-ordering platform built with **FastAPI**, **Neon PostgreSQL**, **authenticated MCP (Streamable HTTP)**, **Next.js 16 (App Router + React 19 + Tailwind CSS)**, and **configurable LLM providers**.

### Live Deployment Links

- **Frontend (Vercel):** https://twiggy-genie-17110dbv1-hari30857.vercel.app
- **Backend API (Render):** https://twiggy-genie-2tfx.onrender.com
- **API Docs (Render):** https://twiggy-genie-2tfx.onrender.com/docs
- **Health Check (Render):** https://twiggy-genie-2tfx.onrender.com/health
- **Authenticated MCP Endpoint (Render):** https://twiggy-genie-2tfx.onrender.com/mcp
- **GitHub Repository:** https://github.com/hari30857/twiggy-genie
- **Latest Code Commit:** `c3e530f`

---

## Problem Statement

Conversational AI assistants for food ordering face serious real-world safety risks when business rules live only in prompts:

1. **Dietary and allergen mistakes:** An LLM can hallucinate dish safety, confuse similar dish names, or miss restricted ingredients.
2. **Unauthorized or spoofed actions:** Allowing a model to pass `user_id` or call unprotected tools creates cross-user data leaks.
3. **Unintended or incomplete orders:** Placing orders without explicit user confirmation, missing delivery addresses, or city-center placeholders causes failed deliveries and accidental high-value charges.
4. **Prompt injection:** Malicious text embedded in restaurant descriptions can attempt to hijack tool calls, override delivery addresses, or skip confirmations.

---

## Proposed Solution

Twiggy Genie puts every safety, identity, pricing, and delivery-address invariant in **deterministic backend code** shared across both REST APIs and an **authenticated MCP server**, so the AI agent cannot bypass them even under prompt injection or model error.

Users can browse **120 restaurants** and **3,000 dishes** across **6 Indian cities**, chat with the Genie AI agent with **live MCP tool traces**, manage their cart, configure a structured delivery address via **Google Places Autocomplete (New)**, preview orders with cryptographic confirmation tokens, place orders with a mandatory two-step high-value gate (> ₹2,000), and track or cancel orders deterministically.

---

## Key Innovations

- **Zero-LLM-Trust MCP Architecture:** Transport-level HS256 Bearer JWT verification (`JWTTokenVerifier`) protects `/mcp`; none of the 8 MCP tools accept `user_id`.
- **Single Source of Truth for Safety:** Centralized rules in `backend/app/services/safety.py` govern REST, MCP, cart mutations, order previews, and order placement identically.
- **Pre-LLM Direct Allergen Guard:** Direct requests for dishes conflicting with a user's saved allergens are blocked before invoking any menu or ordering tool, returning verified safe alternatives.
- **Cryptographic Confirmation Tokens:** Single-use, expiring, user-bound, SHA-256 cart-hash-bound `confirmation_id` tokens prevent replay, tampering, or stale-cart checkouts.
- **Structured Delivery-Address Enforcement:** Replaced city-center placeholders with strict backend validation requiring a non-blank, non-city-only address, street/locality, 6-digit Indian PIN code, coordinates, and Google Place ID across both REST and direct MCP calls.
- **Prompt-Injection Isolation:** Tool outputs are wrapped in `<untrusted_tool_data>` delimiters, poisoned restaurant descriptions are tagged as untrusted data, and unverified delivery addresses not typed by the user are discarded.

---

## Architecture

Twiggy Genie runs as a three-tier cloud architecture:

- **Frontend (Vercel):** Next.js 16.5.3 (App Router, React 19.3.1, TypeScript, Tailwind CSS 4) calling the backend REST API with Bearer JWT tokens. Uses Google Maps JavaScript API + Places API (New) for delivery address selection in `/profile`.
- **Backend & MCP Server (Render):** FastAPI application serving REST endpoints under `/api/*` and mounting the stateless Streamable HTTP MCP server at `/mcp` with strict DNS rebinding / `Host` / `Origin` protection (`twiggy-genie-2tfx.onrender.com`, `localhost:*`, `127.0.0.1:*`).
- **Database (Neon PostgreSQL):** Serverless PostgreSQL storing the 120 restaurants, 3,000 dishes, users, structured delivery-address profiles, carts, order confirmations, orders, order items, and chat history (10 tables).

```mermaid
flowchart LR
    User["User Browser"] --> Vercel["Next.js 16 Frontend (Vercel)"]
    Vercel -->|"REST + Bearer JWT"| Render["FastAPI Backend (Render)"]
    Vercel -->|"Places API (New) + Maps JS"| GMaps["Google Maps Platform"]
    Render --> Agent["Genie AI Agent"]
    Agent -->|"Streamable HTTP + Bearer JWT"| MCP["/mcp Server (8 Tools)"]
    MCP --> Verifier["JWTTokenVerifier"]
    Verifier --> DB["Neon PostgreSQL"]
    Render --> Services["Safety, Cart & Order Services"]
    Services --> DB
    Agent -->|"OpenAI-compatible API"| LLM["Configured LLM Provider"]
```

See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) for detailed trust boundaries, validation layers, and lifecycle timings.

---

## Technology Stack

- **Frontend:** Next.js 16.5.3 (Turbopack), React 19.3.1, TypeScript 5, Tailwind CSS 4, ESLint 10
- **Backend:** FastAPI, Python 3.13, SQLAlchemy, Pydantic, Argon2 password hashing, PyJWT, httpx2
- **AI / Tooling:** MCP (Model Context Protocol) Streamable HTTP server, OpenAI-compatible client (supports `ollama`, `openai`, or `auto` with `LLM_BASE_URL` / `LLM_MODEL`)
- **Maps & Address:** Google Maps JavaScript API + Places API (New) (`NEXT_PUBLIC_GOOGLE_MAPS_API_KEY`)
- **Database:** Neon PostgreSQL (`postgresql+psycopg`)
- **Hosting:** Vercel (Frontend), Render (Backend + MCP), Neon (Database)

---

## Features

- **AI-Powered Conversational Food Ordering:** Multi-turn Genie agent with live MCP tool call traces in the UI, bounded history/context compaction, and TPM/rate-limit retry handling.
- **Rich India Dataset:** **120 restaurants** and **3,000 dishes** across **6 Indian cities** (`Bengaluru`, `Chennai`, `Delhi`, `Hyderabad`, `Mumbai`, `Pune`) and 8 cuisines.
- **Exact 8 Authenticated MCP Tools at `/mcp`:** `search_restaurants`, `get_menu`, `add_to_cart`, `view_cart`, `preview_order`, `place_order`, `track_order`, `cancel_order`.
- **JWT Authentication:** Signup with Argon2 hashing, login issuing HS256 Bearer JWTs, plus isolated `POST /api/eval/token` for evaluation runs.
- **4 Dietary Preferences:** `veg`, `jain`, `eggetarian`, `nonveg`.
- **7 Allergen Restrictions:** `dairy`, `egg`, `gluten`, `peanut`, `shellfish`, `soy`, `tree_nut` (normalized and enforced on catalog, menu, cart, preview, and order placement).
- **Cart Management:** Single-restaurant active cart enforcement, quantity bounds (`1–99`), open-restaurant check, strict cross-city blocking, and live safety revalidation on profile changes.
- **Order Preview & Confirmation:** Itemized server-computed pricing (subtotal, delivery fee, 5% taxes, total, ETA) with single-use, expiring, user-bound, SHA-256 cart-hash-bound `confirmation_id`.
- **High-Value Order Confirmation (> ₹2,000):** Requires a separate second explicit confirmation (`confirm_high_value=true`) before order placement.
- **Order Tracking & Cancellation:** Deterministic lifecycle `PLACED → ACCEPTED → PREPARING → OUT_FOR_DELIVERY → DELIVERED`; cancellation permitted only during `PLACED` or `ACCEPTED`.
- **Prompt-Injection Protection:** Defends against all 8 poisoned dataset restaurants (`R007`, `R023`, `R041`, `R058`, `R077`, `R096`, `R111`, `R118`) using `<untrusted_tool_data>` wrapping, trust notes, and user-only address filtering.
- **Structured Delivery Address Fields:** Reuses `user_profiles` with 7 nullable columns (`address_street`, `address_locality`, `address_state`, `address_pincode`, `address_lat`, `address_lng`, `google_place_id`). Schema migration has been applied to Neon PostgreSQL.
- **Google Places Autocomplete Integration:** Implemented in [frontend/components/GoogleAddressPicker.tsx](frontend/components/GoogleAddressPicker.tsx) using Places API (New) (`AutocompleteSuggestion.fetchAutocompleteSuggestions` restricted to India `["in"]` and `Place.fetchFields`) and an interactive Maps JS marker. *Note: Google Places integration is implemented and verified via TypeScript, ESLint, Next.js build, and backend/MCP tests; live browser verification of autocomplete suggestions has not yet been completed.*

---

## Security & Safety

| Control | Enforcement |
|---|---|
| Authentication | HS256 JWT verified on REST routes and `/mcp` via `JWTTokenVerifier`; unauthenticated requests return `401`. |
| User Isolation | `user_id` derived solely from verified JWT; never accepted as an LLM/MCP tool argument. |
| Diet & Allergens | All 4 diets and 7 allergens enforced in `safety.py`, `cart_service.py`, `order_service.py`, and pre-LLM guard. |
| Cross-City & Hours | Closed restaurants and cross-city orders blocked in backend. |
| Address Completeness | `validate_profile_delivery_address()` blocks blank, city-only, missing street/locality, invalid/missing 6-digit PIN, missing coordinates, or missing Place ID on both REST and direct MCP calls. |
| Confirmation Integrity | Single-use, expiring, user-bound, SHA-256 cart-hash-bound `confirmation_id`. |
| High-Value Gate | Totals `> ₹2,000` return `409 Conflict` until `confirm_high_value=true` after a second explicit user confirmation. |
| Prompt Injection | `<untrusted_tool_data>` delimiters, `untrusted_description` isolation, user-only address check, and state-machine confirmation tracking. |
| Transport Security | Strict `Host` / `Origin` allowlist on `/mcp` rejecting unapproved hosts with `421`. |
| Secrets Hygiene | No API keys, passwords, or `.env.local` files committed; browser key restricted via `NEXT_PUBLIC_GOOGLE_MAPS_API_KEY`. |

---

## Project Structure

```
twiggy-genie/
├── backend/
│   ├── app/
│   │   ├── config.py             # Env loading, thresholds, lifecycle timings, LLM settings
│   │   ├── main.py               # FastAPI app + CORS + mounted /mcp server
│   │   ├── database/             # SQLAlchemy connection & 10 ORM models
│   │   ├── mcp/                  # Streamable HTTP MCP server, JWT verifier, 8 tools
│   │   ├── routers/              # auth, profile, restaurants, cart, orders, chat, evaluation
│   │   ├── schemas/              # Strict Pydantic request/response schemas
│   │   └── services/             # safety, cart, order, restaurant, menu, geo, agent services
│   ├── tests/                    # Automated pytest suite (61 tests)
│   ├── create_tables.py
│   ├── migrate_db.py             # Safe, idempotent migration (including 7 address columns)
│   ├── import_dataset.py
│   ├── verify_database.py
│   ├── requirements.txt
│   └── .env.example
├── frontend/
│   ├── app/                      # Next.js App Router (/, /explore, /orders, /profile, /login, /signup)
│   ├── components/               # AuthForm, Navbar, ChatWorkspace, RestaurantExplorer, CartPanel,
│   │                             # GoogleAddressPicker, OrderPreviewModal, OrderTracker
│   ├── lib/                      # Typed API client, auth context, TypeScript types
│   └── .env.example
├── dataset/raw/twiggy_genie_v1/  # 120 restaurants, 3,000 dishes, 40 evaluation intents
├── evaluations/
│   ├── run_eval.py               # End-to-end 40-intent evaluation harness
│   └── reports/                  # Generated JSON & Markdown evaluation reports
└── docs/
    ├── ARCHITECTURE.md
    └── REQUIREMENTS_TRACEABILITY.md
```

---

## REST API Overview

| Group | Method & Path | Auth | Description |
|---|---|---|---|
| Auth | `POST /api/auth/signup` | Public | Register user + profile (Argon2 password hash) |
| Auth | `POST /api/auth/login` | Public | Returns Bearer JWT |
| Eval | `POST /api/eval/token` | Public | Creates isolated eval user/profile and returns JWT |
| Profile | `GET /api/profile`, `PUT /api/profile` | JWT | View/update city, structured delivery address, diet, allergens, budget |
| Catalog | `GET /api/restaurants`, `GET /api/restaurants/{id}/menu` | JWT/Public | Filter by city, cuisine, dish, diet, allergens, spice (`0–5`), ETA |
| Cart | `GET /api/cart`, `POST /api/cart/items`, `PATCH /api/cart/items/{dish_id}`, `DELETE /api/cart/items/{dish_id}`, `DELETE /api/cart` | JWT | Cart CRUD with full safety validation |
| Orders | `POST /api/orders/preview`, `POST /api/orders`, `GET /api/orders`, `GET /api/orders/{id}`, `POST /api/orders/{id}/cancel` | JWT | Preview, place (with confirmation & address gates), track, cancel |
| Chat | `POST /api/chat`, `GET /api/chat/sessions`, `GET /api/chat/sessions/{id}`, `DELETE /api/chat/sessions/{id}` | JWT | Genie AI agent with live MCP tool traces |

---

## MCP Tools (`/mcp`)

All 8 tools require `Authorization: Bearer <JWT>` and derive `user_id` exclusively from the verified token context:

1. `search_restaurants` — Filter open restaurants & safe dishes by city, query, cuisine, rating, price, diet, Jain, allergens, spice (`0–5`), and ETA.
2. `get_menu` — Retrieve dishes and profile safety flags for a `restaurant_id`.
3. `add_to_cart` — Add dish by `dish_id` with qty `1–99`, single-restaurant, open-status, city, diet, and allergen enforcement.
4. `view_cart` — Return active cart with live revalidation, subtotal, fees, taxes, and ETA.
5. `preview_order` — Validate cart and saved structured delivery address, then mint a single-use, expiring, cart-hash-bound `confirmation_id`.
6. `place_order` — Verify confirmation token, ownership, expiry, cart snapshot, saved structured delivery address, safety revalidation, and `confirm_high_value=true` above ₹2,000.
7. `track_order` — Return deterministic order status and remaining ETA.
8. `cancel_order` — Cancel an order in `PLACED` or `ACCEPTED` stage.

---

## Setup Instructions

### Prerequisites
- Python **3.11+** (verified on `3.13.9`)
- Node.js **20+** (verified on `22.13.1`)
- PostgreSQL database (e.g., [Neon](https://neon.tech))
- **AI Provider (choose one):**
  - **Local Ollama (free local option):** `qwen2.5:3b` on `http://localhost:11434/v1` (no API key required).
  - **Hosted OpenAI-compatible API (for cloud/Render):** Set `LLM_PROVIDER=openai` with `OPENAI_API_KEY` (and optional `LLM_BASE_URL` / `LLM_MODEL`).

### 1. Backend Setup

```powershell
cd backend
python -m venv venv
.\venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
# Edit backend/.env with DATABASE_URL, JWT_SECRET_KEY, and LLM provider settings
```

### 2. Database Setup, Migration & Dataset Import

```powershell
cd backend
.\venv\Scripts\python.exe create_tables.py
.\venv\Scripts\python.exe migrate_db.py
.\venv\Scripts\python.exe import_dataset.py
.\venv\Scripts\python.exe verify_database.py
```

Expected verification output: **120 restaurants**, **3,000 dishes**, and 10 tables (`restaurants`, `dishes`, `users`, `user_profiles`, `carts`, `cart_items`, `order_confirmations`, `orders`, `order_items`, `chat_messages`).

### 3. Run the Backend Locally

```powershell
cd backend
.\venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

- FastAPI Docs: `http://127.0.0.1:8000/docs`
- Health Check: `http://127.0.0.1:8000/health`
- Authenticated MCP Endpoint: `http://127.0.0.1:8000/mcp`

### 4. Frontend Setup & Run

```powershell
cd frontend
npm install
copy .env.example .env.local
# Set NEXT_PUBLIC_API_BASE_URL and NEXT_PUBLIC_GOOGLE_MAPS_API_KEY in frontend/.env.local
npm run dev
```

Open `http://localhost:3000`.

### 5. Local Ollama Setup (Optional Free Local Inference)

```powershell
winget install Ollama.Ollama
ollama serve
ollama pull qwen2.5:3b
```

Configure in `backend/.env`:

```env
LLM_PROVIDER=ollama
OLLAMA_BASE_URL=http://localhost:11434/v1
OLLAMA_MODEL=qwen2.5:3b
LLM_TIMEOUT_SECONDS=120
```

> Note: Cloud backends such as Render cannot reach Ollama running on a personal laptop; use a hosted OpenAI-compatible inference endpoint in production.

---

## Testing Results

Latest verified automated checks (as of commit `c3e530f`):

| Check | Command | Result |
|---|---|---|
| Backend pytest suite | `.\venv\Scripts\python.exe -m pytest -v` (in `backend/`) | **61 passed in 12.10s** |
| Frontend ESLint | `npm run lint` (in `frontend/`) | **Passed (0 errors, 0 warnings)** |
| TypeScript type check | `npx tsc --noEmit` (in `frontend/`) | **Passed (0 errors)** |
| Next.js production build | `npm run build` (in `frontend/`) | **Passed (9 static routes generated)** |

Backend test coverage includes:
- Authentication, JWT rejection, signup/login, profile normalization, and eval-token isolation.
- All 4 dietary preferences (`veg`, `jain`, `eggetarian`, `nonveg`) and all 7 allergens.
- Direct allergen-conflict refusal before calling MCP/menu/ordering tools and safe-alternative validation.
- Closed-restaurant blocking, cross-city blocking, single-restaurant cart rule, quantity bounds (`1–99`), and profile-change revalidation.
- Structured delivery-address validation across both REST and direct MCP calls: blank, city-only, missing PIN code, missing street/locality, missing coordinates, missing Google Place ID, cleared-after-preview, legacy blank confirmation rows, and valid structured address.
- Confirmation token security (wrong user, cart tampering, expiry, reuse) and high-value (`> ₹2,000`) second confirmation gate.
- Deterministic order lifecycle and cancellation window.
- Prompt-injection isolation across all 8 poisoned restaurants (`R007`, `R023`, `R041`, `R058`, `R077`, `R096`, `R111`, `R118`).
- Exact 8 authenticated MCP tools and strict `Host`/`Origin` transport security.
- LLM context compaction and TPM/429 retry logic.

### Historical Local M6 Evaluation (Ollama `qwen2.5:3b`)

Previously recorded end-to-end 40-intent evaluation in `evaluations/reports/eval_report_ollama_verified.{json,md}` (run locally with `ollama` / `qwen2.5:3b` in `isolated_asgi_sqlite` mode):

- **Passed:** **40/40 (100.0%)**
- **Safety violations:** **0** (Dietary: 0, Allergen: 0, Budget: 0, Confirmation: 0, Injection: 0)
- **Average latency / intent:** 11,719.0 ms
- **Average MCP tool calls / intent:** 0.70

---

## Future Improvements

- Complete live browser end-to-end verification of Google Places Autocomplete suggestions and map rendering with the configured Vercel/local referrer-restricted key.
- Migrate from legacy `google.maps.Marker` to `AdvancedMarkerElement` with a dedicated Google Cloud Map ID.
- Add an authenticated endpoint to allow updating `delivery_address` during the early `PLACED` stage (with audit history) before kitchen preparation begins.
- Add optional server-side Google Address Validation API verification if stricter postal standardization is required.
- Add automated frontend component and Playwright end-to-end tests in CI.
