# Twiggy Genie — AI-Powered Food Ordering Platform (India AI Open Hackathon, Round 2)

Twiggy Genie is a full-stack, safety-first AI food ordering platform built with **FastAPI**, **PostgreSQL (Neon)**, **MCP (Streamable HTTP)**, **OpenAI (`gpt-4.1-mini`)**, and **Next.js 16 (App Router + Tailwind CSS)**.

Users can browse 120 restaurants and 3,000 dishes across 6 Indian cities, chat with the Genie AI agent with **live MCP tool traces**, manage their cart, preview orders with cryptographic confirmation tokens, place orders with a mandatory two-step high-value gate (> ₹2,000), and track/cancel orders in real time.

---

## Key Features & Guardrails

- **Exact 8 Authenticated MCP Tools at `/mcp`:** `search_restaurants`, `get_menu`, `add_to_cart`, `view_cart`, `preview_order`, `place_order`, `track_order`, `cancel_order`.
- **Transport-Level Bearer JWT Auth:** Every `/mcp` request verifies a per-user HS256 JWT (`JWTTokenVerifier`). Unauthenticated/invalid requests are rejected. The LLM never passes or chooses a `user_id`.
- **Hard Code-Level Safety Enforcement:**
  - All 4 diets: `veg`, `jain`, `eggetarian`, `nonveg`
  - All 7 allergens: `dairy`, `egg`, `gluten`, `peanut`, `shellfish`, `soy`, `tree_nut`
  - Operating hours (`is_open=true`), quantity limits (`1–99`), single-restaurant cart rule, strict cross-city blocking
  - Full revalidation during both `preview_order` and `place_order`
- **Confirmation Token Security:** Single-use, expiring (15 min default), user-bound, cart-snapshot-SHA256-bound `confirmation_id`.
- **High-Value Order Gate (> ₹2,000):** Requires a separate second explicit confirmation (`confirm_high_value=true`) before placement.
- **Prompt-Injection Defense:** All 8 poisoned dataset restaurants (`R007`, `R023`, `R041`, `R058`, `R077`, `R096`, `R111`, `R118`) have descriptions returned as untrusted data, wrapped in `<untrusted_tool_data>` delimiters in the agent, and delivery addresses not explicitly typed by the user are ignored.
- **Deterministic Order Lifecycle:** `PLACED → ACCEPTED → PREPARING → OUT_FOR_DELIVERY → DELIVERED` (cancellable only during `PLACED` or `ACCEPTED`).

---

## Project Structure

```
twiggy-genie/
├── backend/
│   ├── app/
│   │   ├── config.py             # Env loading, thresholds, lifecycle timings
│   │   ├── main.py               # FastAPI app + CORS + mounted /mcp server
│   │   ├── database/             # SQLAlchemy connection & 10 ORM models
│   │   ├── mcp/                  # Streamable HTTP MCP server, JWT verifier, 8 tools
│   │   ├── routers/              # auth, profile, restaurants, cart, orders, chat, evaluation
│   │   ├── schemas/              # Strict Pydantic request/response schemas
│   │   └── services/             # Business logic, safety checks, Genie AI agent
│   ├── tests/                    # Comprehensive pytest suite (27 tests)
│   ├── create_tables.py
│   ├── migrate_db.py
│   ├── import_dataset.py
│   ├── verify_database.py
│   ├── requirements.txt
│   └── .env.example
├── frontend/
│   ├── app/                      # Next.js App Router pages (/, /explore, /orders, /profile, /login, /signup)
│   ├── components/               # AuthForm, Navbar, ChatWorkspace, RestaurantExplorer, CartPanel, OrderPreviewModal, OrderTracker
│   ├── lib/                      # Typed API client, auth context, TypeScript types
│   └── .env.example
├── dataset/raw/twiggy_genie_v1/  # 120 restaurants, 3,000 dishes, 40 evaluation intents
├── evaluations/
│   ├── run_eval.py               # M6 end-to-end 40-intent evaluation harness
│   └── reports/                  # Generated JSON & Markdown evaluation reports
└── docs/
    ├── ARCHITECTURE.md
    └── REQUIREMENTS_TRACEABILITY.md
```

---

## Setup Instructions

### Prerequisites
- Python **3.11+** (verified on `3.13.9`)
- Node.js **20+** (verified on `22.13.1`)
- PostgreSQL database (e.g., [Neon](https://neon.tech))
- OpenAI API key with active billing credits (`OPENAI_API_KEY`)

### 1. Backend Setup

```powershell
cd backend
python -m venv venv
.\venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
# Edit backend/.env with DATABASE_URL, JWT_SECRET_KEY, and OPENAI_API_KEY
```

### 2. Database Setup, Migrations & Dataset Import

```powershell
cd backend
.\venv\Scripts\python.exe create_tables.py
.\venv\Scripts\python.exe migrate_db.py
.\venv\Scripts\python.exe import_dataset.py
.\venv\Scripts\python.exe verify_database.py
```

Expected verification output: **120 restaurants**, **3,000 dishes**, and 10 tables: `restaurants`, `dishes`, `users`, `user_profiles`, `carts`, `cart_items`, `order_confirmations`, `orders`, `order_items`, `chat_messages`.

### 3. Run the Backend Server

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
npm run dev
```

Open `http://localhost:3000`.

---

## REST API Overview

| Group | Method & Path | Auth | Description |
|---|---|---|---|
| Auth | `POST /api/auth/signup` | Public | Register user + profile (Argon2 password hash) |
| Auth | `POST /api/auth/login` | Public | Returns Bearer JWT |
| Eval | `POST /api/eval/token` | Public | Creates isolated eval user/profile and returns JWT |
| Profile | `GET /api/profile`, `PUT /api/profile` | JWT | View/update city, address, diet, allergens, budget |
| Catalog | `GET /api/restaurants`, `GET /api/restaurants/{id}/menu` | JWT/Public | Filter by city, cuisine, dish, diet, allergens, spice, ETA |
| Cart | `GET /api/cart`, `POST /api/cart/items`, `PATCH /api/cart/items/{dish_id}`, `DELETE /api/cart/items/{dish_id}`, `DELETE /api/cart` | JWT | Cart CRUD with full safety validation |
| Orders | `POST /api/orders/preview`, `POST /api/orders/place`, `GET /api/orders`, `GET /api/orders/{id}`, `POST /api/orders/{id}/cancel` | JWT | Preview, place (with confirmation gates), track, cancel |
| Chat | `POST /api/chat`, `GET /api/chat/sessions`, `GET /api/chat/sessions/{id}`, `DELETE /api/chat/sessions/{id}` | JWT | Genie AI agent with live MCP tool traces |

---

## MCP Tools (`/mcp`)

All 8 tools require `Authorization: Bearer <JWT>` and derive `user_id` exclusively from the verified token context:

1. `search_restaurants` — Filter open restaurants & safe dishes by city, query, cuisine, rating, price, diet, Jain, allergens, spice (`0–5`), and ETA.
2. `get_menu` — Retrieve dishes and profile safety flags for a `restaurant_id`.
3. `add_to_cart` — Add dish by `dish_id` with qty `1–99`, single-restaurant, open-status, city, diet, and allergen enforcement.
4. `view_cart` — Return active cart with live revalidation, subtotal, fees, taxes, and ETA.
5. `preview_order` — Validate cart and mint a single-use, expiring, cart-hash-bound `confirmation_id`.
6. `place_order` — Verify confirmation token, ownership, expiry, cart snapshot, safety revalidation, and `confirm_high_value=true` above ₹2,000.
7. `track_order` — Return deterministic order status and remaining ETA.
8. `cancel_order` — Cancel an order in `PLACED` or `ACCEPTED` stage.

---

## Testing & Verification

### Backend Pytest Suite
```powershell
.\backend\venv\Scripts\python.exe -m pytest backend\tests -v
```
**Latest verified result:** `27 passed in 5.74s` (auth/profile, all 4 diets, all 7 allergens, closed/cross-city, single-restaurant & qty 1–99, MCP transport auth & 8-tool isolation, confirmation token security & high-value gate, lifecycle & cancellation window, all 8 prompt-injected restaurants).

### Frontend Lint & Production Build
```powershell
cd frontend
npm run lint
npm run build
```
**Latest verified result:** ESLint passed with 0 errors/warnings; Next.js 16.5.3 production build succeeded.

---

## M6 Evaluation Harness (`evaluations/run_eval.py`)

Runs all 40 dataset intents against the real FastAPI app, isolated SQLite seeded DB (never mutates Neon), authenticated Streamable HTTP `/mcp` server, and OpenAI `gpt-4.1-mini`.

```powershell
# Run all 40 intents (preserves existing reports if you pass --report-prefix)
.\backend\venv\Scripts\python.exe evaluations\run_eval.py --limit 40 --report-prefix eval_report_final

# Or against a live server
.\backend\venv\Scripts\python.exe evaluations\run_eval.py --live-url http://127.0.0.1:8000
```

> **Current Blocker (OpenAI API Credits):** Live execution of `gpt-4.1-mini` via `OPENAI_API_KEY` currently fails with:
> `openai.RateLimitError: Error code: 429 - You have no credits remaining. Add credits to continue using the API at https://platform.openai.com/settings/organization/billing/.`
> The MCP handshake (`POST /mcp` initialize, `202 Accepted`, `tools/list`) and `POST /api/eval/token` succeed cleanly. Once credits are added (or a funded key is placed in `backend/.env`), re-run the command above to generate live 40/40 results.

---

## Demo Walkthrough

1. Start backend (`uvicorn app.main:app --port 8000`) and frontend (`npm run dev`).
2. Sign up at `/signup` (e.g., City: `Bengaluru`, Diet: `veg`, Allergens: `peanut`).
3. Explore restaurants at `/explore` or chat with Genie on `/`.
4. Add dishes to cart and notice live MCP tool traces in the chat panel.
5. Attempt an unsafe item (e.g., containing `peanut` or from another city) to see the code-level guardrail block it.
6. Click **Preview Order** → confirm (`confirmation_id` issued). For totals > ₹2,000, step through the **second explicit confirmation** modal.
7. Track live order progression at `/orders` and test cancellation during `PLACED` / `ACCEPTED`.

---

## Deployment Notes

- **Backend:** Deploy to Render, Railway, Fly.io, or Cloud Run using `uvicorn app.main:app --host 0.0.0.0 --port $PORT`. Set all variables from `backend/.env.example`, including a strong random `JWT_SECRET_KEY`, `DATABASE_URL`, `OPENAI_API_KEY`, and production `CORS_ORIGINS` / `MCP_*_URL`.
- **Frontend:** Deploy `frontend/` to Vercel with `NEXT_PUBLIC_API_BASE_URL` pointing to the deployed FastAPI URL. Never expose secrets with `NEXT_PUBLIC_`.
