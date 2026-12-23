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
- **AI Provider (choose one):**
  - **Local Ollama (free, recommended for laptop demos):** No OpenAI API key or billing required.
  - **OpenAI API (optional, recommended for cloud deployment):** Requires `OPENAI_API_KEY` with billing credits.

### 1. Local AI Setup with Ollama (Windows — Free)

> **Recommended model for this laptop (verified specs):**
> HP Victus 15-fa0xxx · 16 logical CPUs · 16 GB RAM (~3.4 GB free during inspection) · **NVIDIA GeForce RTX 3050 Laptop GPU (4 GB VRAM)** · ~19.7 GB free on `C:`
> - **Primary recommendation:** `qwen2.5:3b` (~1.9 GB disk, fits inside 4 GB VRAM, strong tool/function calling support)
> - **Ultra-light fallback:** `llama3.2:1b` (~1.3 GB disk)

Install Ollama on Windows (PowerShell):

```powershell
# Option A: winget (recommended)
winget install Ollama.Ollama

# Option B: Direct installer download
# https://ollama.com/download/windows
```

After installation, **open a new PowerShell window** and run:

```powershell
# Verify installation
ollama --version

# Start local Ollama server (runs on http://127.0.0.1:11434)
ollama serve
```

In another PowerShell window, pull the recommended lightweight model and verify it responds:

```powershell
ollama pull qwen2.5:3b
ollama run qwen2.5:3b "Say hello in one sentence."
```

Configure `backend/.env` for local Ollama (no `OPENAI_API_KEY` required):

```env
LLM_PROVIDER=ollama
OLLAMA_BASE_URL=http://localhost:11434/v1
OLLAMA_MODEL=qwen2.5:3b
LLM_TIMEOUT_SECONDS=120
```

> **Optional OpenAI mode:** Set `LLM_PROVIDER=openai` and provide `OPENAI_API_KEY=sk-...` (with `LLM_MODEL=gpt-4.1-mini`). When `LLM_PROVIDER=auto`, the backend automatically uses OpenAI if `OPENAI_API_KEY` is present and falls back to local Ollama otherwise.

> **Important Cloud Deployment Note:** Local Ollama (`http://localhost:11434/v1`) only runs on the machine where Ollama is installed and running. Remote cloud deployments (e.g., Render/Railway/Cloud Run + Vercel) **cannot** reach a developer's laptop Ollama server. For cloud deployment, either set `LLM_PROVIDER=openai` (or another hosted OpenAI-compatible endpoint via `LLM_BASE_URL`) or deploy a separate GPU-backed Ollama service reachable over HTTPS.

### 2. Backend Setup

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

Runs dataset intents against the real FastAPI app, isolated SQLite seeded DB (never mutates Neon), authenticated Streamable HTTP `/mcp` server, and the configured LLM provider (`ollama` or `openai`). Every JSON and Markdown report explicitly records `provider` and `model`.

```powershell
# Run with local Ollama (no OPENAI_API_KEY required)
.\backend\venv\Scripts\python.exe evaluations\run_eval.py --provider ollama --model qwen2.5:3b --limit 40 --report-prefix eval_report_ollama

# Run with OpenAI (requires funded OPENAI_API_KEY)
.\backend\venv\Scripts\python.exe evaluations\run_eval.py --provider openai --model gpt-4.1-mini --limit 40 --report-prefix eval_report_openai

# Or against a live running server
.\backend\venv\Scripts\python.exe evaluations\run_eval.py --live-url http://127.0.0.1:8000 --report-prefix eval_report_live
```

> **Current Status (Honest Reporting):**
> - OpenAI run (`gpt-4.1-mini`) is blocked by exhausted billing credits (`429 - You have no credits remaining`).
> - Ollama run (`qwen2.5:3b`) requires installing Ollama locally and pulling the model (`winget install Ollama.Ollama` → `ollama pull qwen2.5:3b`).
> - No evaluation results are fabricated.

---

## Startup Commands After Computer Restart (PowerShell)

Open **3 PowerShell terminals** from `C:\Users\hp\Desktop\twiggy-genie`:

**Terminal 1 — Local Ollama:**
```powershell
ollama serve
```

**Terminal 2 — FastAPI Backend + `/mcp` Server (using Ollama):**
```powershell
cd C:\Users\hp\Desktop\twiggy-genie\backend
$env:LLM_PROVIDER="ollama"
$env:OLLAMA_MODEL="qwen2.5:3b"
$env:OLLAMA_BASE_URL="http://localhost:11434/v1"
.\venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

**Terminal 3 — Next.js Frontend:**
```powershell
cd C:\Users\hp\Desktop\twiggy-genie\frontend
npm run dev
```

Open `http://localhost:3000`.

---

## Step-by-Step Laptop Demo Guide

1. Start backend (`uvicorn app.main:app --port 8000`) and frontend (`npm run dev`).
2. Sign up at `/signup` (e.g., City: `Bengaluru`, Diet: `veg`, Allergens: `peanut`).
3. Explore restaurants at `/explore` or chat with Genie on `/`.
4. Add dishes to cart and notice live MCP tool traces in the chat panel.
5. Attempt an unsafe item (e.g., containing `peanut` or from another city) to see the code-level guardrail block it.
6. Click **Preview Order** → confirm (`confirmation_id` issued). For totals > ₹2,000, step through the **second explicit confirmation** modal.
7. Track live order progression at `/orders` and test cancellation during `PLACED` / `ACCEPTED`.

---

## Deployment Notes

- **Local Laptop Demo:** Use `LLM_PROVIDER=ollama` with `qwen2.5:3b` running on `http://localhost:11434/v1`.
- **Cloud Deployment (Backend):** Deploy to Render, Railway, Fly.io, or Cloud Run using `uvicorn app.main:app --host 0.0.0.0 --port $PORT`. Set all variables from `backend/.env.example`, including a strong random `JWT_SECRET_KEY`, `DATABASE_URL`, and production `CORS_ORIGINS` / `MCP_*_URL`. Note that remote cloud servers **cannot** use a laptop's local Ollama; configure `LLM_PROVIDER=openai` (with `OPENAI_API_KEY`) or a hosted OpenAI-compatible inference server (`LLM_BASE_URL`).
- **Cloud Deployment (Frontend):** Deploy `frontend/` to Vercel with `NEXT_PUBLIC_API_BASE_URL` pointing to the deployed FastAPI URL. Never expose secrets with `NEXT_PUBLIC_`.
