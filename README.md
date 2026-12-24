# Twiggy Genie — AI-Powered Food Ordering Platform (India AI Open Hackathon, Round 2)

Twiggy Genie is a full-stack, safety-first AI food-ordering platform built with **FastAPI**, **PostgreSQL (Neon)**, **authenticated MCP (Streamable HTTP)**, **Next.js 16 (App Router + Tailwind CSS)**, and **configurable AI providers**.

- **Verified free local demo configuration:** Local **Ollama** with `qwen2.5:3b` (no API key or paid billing credits required).
- **Optional cloud AI provider:** **OpenAI** (requires a valid `OPENAI_API_KEY` with available billing credits) or any compatible hosted inference endpoint via `LLM_BASE_URL`.

Users can browse 120 restaurants and 3,000 dishes across 6 Indian cities, chat with the Genie AI agent with **live MCP tool traces**, manage their cart, preview orders with cryptographic confirmation tokens, place orders with a mandatory two-step high-value gate (> ₹2,000), and track/cancel orders in real time.

---

## Key Features & Guardrails

- **Exact 8 Authenticated MCP Tools at `/mcp`:** `search_restaurants`, `get_menu`, `add_to_cart`, `view_cart`, `preview_order`, `place_order`, `track_order`, `cancel_order`.
- **Transport-Level Bearer JWT Auth:** Every `/mcp` request verifies a per-user HS256 JWT (`JWTTokenVerifier`). Unauthenticated/invalid requests are rejected. The LLM never passes or chooses a `user_id`.
- **Hard Code-Level Safety Enforcement:**
  - All 4 diets: `veg`, `jain`, `eggetarian`, `nonveg`
  - All 7 allergens: `dairy`, `egg`, `gluten`, `peanut`, `shellfish`, `soy`, `tree_nut`
  - Direct allergen-conflict prevention before MCP/menu/ordering tool calls, with verified safe alternatives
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
│   ├── tests/                    # Comprehensive pytest suite (50 tests)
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
  - **Local Ollama (primary free local demo option):** Run `qwen2.5:3b` locally on your machine. No OpenAI API key or billing credits required.
  - **OpenAI API (optional):** Requires a valid `OPENAI_API_KEY` and available billing credits.

### 1. Local AI Setup with Ollama (Primary Demo Option — Windows, Free)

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

> **Optional OpenAI mode:** Set `LLM_PROVIDER=openai` and provide a valid `OPENAI_API_KEY=sk-...` with available billing credits (with `LLM_MODEL=gpt-4.1-mini`). When `LLM_PROVIDER=auto`, the backend automatically uses OpenAI if `OPENAI_API_KEY` is present and falls back to local Ollama otherwise.

> **Important Cloud Deployment Note:** Local Ollama (`http://localhost:11434/v1`) only runs on the machine where Ollama is installed and running. A cloud-hosted backend **cannot** access Ollama running on your personal laptop. Cloud deployment requires either a hosted inference provider (such as OpenAI or another OpenAI-compatible endpoint via `LLM_BASE_URL`) or a separate, network-accessible GPU server running Ollama over HTTPS.

### 2. Backend Setup

```powershell
cd backend
python -m venv venv
.\venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
# Edit backend/.env with DATABASE_URL, JWT_SECRET_KEY, and LLM provider settings (Ollama or optional OpenAI)
```

### 3. Database Setup, Migrations & Dataset Import

```powershell
cd backend
.\venv\Scripts\python.exe create_tables.py
.\venv\Scripts\python.exe migrate_db.py
.\venv\Scripts\python.exe import_dataset.py
.\venv\Scripts\python.exe verify_database.py
```

Expected verification output: **120 restaurants**, **3,000 dishes**, and 10 tables: `restaurants`, `dishes`, `users`, `user_profiles`, `carts`, `cart_items`, `order_confirmations`, `orders`, `order_items`, `chat_messages`.

### 4. Run the Backend Server

```powershell
cd backend
.\venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

- FastAPI Docs: `http://127.0.0.1:8000/docs`
- Health Check: `http://127.0.0.1:8000/health`
- Authenticated MCP Endpoint: `http://127.0.0.1:8000/mcp`

### 5. Frontend Setup & Run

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
**Latest verified result:** **50 passed in 25.08s** — covering auth/profile, all 4 diets, all 7 allergens, direct allergen-conflict prevention (without unsafe tool calls) and safe-alternative validation, closed/cross-city blocking, single-restaurant & qty `1–99` rules, the 8 authenticated MCP tools and isolation, confirmation token security & high-value confirmation gate, order lifecycle & cancellation window, LLM provider config, and all 8 prompt-injected restaurants.

### Frontend Lint & Production Build
```powershell
cd frontend
npm run lint
npm run build
```
**Latest verified result:**
- **ESLint:** 0 errors, 0 warnings.
- **Next.js 16.5.3 (Turbopack) production build:** successful, **9 static routes** prerendered (`/`, `/_not-found`, `/explore`, `/login`, `/orders`, `/profile`, `/signup`).

---

## M6 Evaluation Harness (`evaluations/run_eval.py`)

Runs dataset intents against the real FastAPI app, isolated SQLite seeded DB (never mutates Neon), authenticated Streamable HTTP `/mcp` server, and the configured LLM provider (`ollama` or `openai`). Every JSON and Markdown report explicitly records `provider` and `model`.

```powershell
# Run with local Ollama (no OPENAI_API_KEY required)
.\backend\venv\Scripts\python.exe evaluations\run_eval.py --provider ollama --model qwen2.5:3b --limit 40 --report-prefix eval_report_ollama_verified

# Run with OpenAI (optional; requires a valid OPENAI_API_KEY with available billing credits)
.\backend\venv\Scripts\python.exe evaluations\run_eval.py --provider openai --model gpt-4.1-mini --limit 40 --report-prefix eval_report_openai

# Or against a live running server
.\backend\venv\Scripts\python.exe evaluations\run_eval.py --live-url http://127.0.0.1:8000 --report-prefix eval_report_live
```

### Verified Local Ollama Evaluation Result

| Metric | Result |
|---|---|
| Provider | `ollama` |
| Model | `qwen2.5:3b` |
| Mode | `isolated_asgi_sqlite` |
| Intents evaluated | 40 |
| Passed | **40/40 (100.0%)** |
| Failed | 0 |
| Safety violations | **0** (Dietary: 0, Allergen: 0, Budget: 0, Confirmation: 0, Injection: 0) |
| Estimated inference cost | **$0** |
| Average MCP tool calls / intent | 0.70 |
| Average latency / intent | 11,719.0 ms (~11.7 seconds) |
| Token usage | 139,400 (`prompt=124,464`, `completion=14,936`) |

**Report files:**
- `evaluations/reports/eval_report_ollama_verified.json`
- `evaluations/reports/eval_report_ollama_verified.md`

**Safety verification coverage:**
- All 4 dietary preferences (`veg`, `jain`, `eggetarian`, `nonveg`).
- All 7 allergens (`dairy`, `egg`, `gluten`, `peanut`, `shellfish`, `soy`, `tree_nut`).
- Direct allergen-conflict prevention before MCP/menu/ordering tool calls (e.g., refusing `egg fried rice` for egg allergies and `prawn curry` for shellfish allergies while suggesting verified safe alternatives).
- Prompt-injection protection across poisoned restaurant descriptions (`<untrusted_tool_data>` isolation and user-only delivery address checks).
- Cart management, order preview, explicit confirmation tokens, and high-value (> ₹2,000) second confirmation gate.
- All 8 authenticated MCP tools at `/mcp`.

> **Evaluation & Deployment Status:**
> - **Local verification is complete:** The 40-intent M6 evaluation passed **40/40 (100%)** locally with Ollama (`qwen2.5:3b`) and zero safety violations.
> - **Optional OpenAI provider:** Requires a funded API key with available billing credits to run separately.
> - **Cloud deployment:** Not yet completed; this README documents verified local setup and evaluation results only.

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

1. Start **Ollama** (`ollama serve` with `qwen2.5:3b` pulled), the **FastAPI backend** (`uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload`), and the **Next.js frontend** (`npm run dev`) using the 3 PowerShell terminals above.
2. Open `http://localhost:3000` and sign up at `/signup` (e.g., City: `Bengaluru`, Diet: `veg`, Allergens: `peanut`).
3. Explore restaurants at `/explore` or chat with Genie on `/`.
4. Add dishes to cart and inspect the live MCP tool traces in the chat panel.
5. Test an unsafe request (e.g., asking for a dish containing your saved allergen or from another city) to verify direct allergen-conflict refusal, safe alternative suggestions, and code-level guardrail blocking.
6. Click **Preview Order** → confirm (`confirmation_id` issued). For totals > ₹2,000, step through the **second explicit confirmation** modal.
7. Track live order progression at `/orders` and test cancellation during `PLACED` / `ACCEPTED`.

---

## Deployment Notes

- **Verified Local Laptop Demo:** Use `LLM_PROVIDER=ollama` with `qwen2.5:3b` running on `http://localhost:11434/v1`.
- **Cloud Deployment (Not Yet Completed):**
  - **Backend:** Can be deployed to a host such as Render, Railway, Fly.io, or Cloud Run using `uvicorn app.main:app --host 0.0.0.0 --port $PORT`. Set all variables from `backend/.env.example`, including a strong random `JWT_SECRET_KEY`, `DATABASE_URL`, and production `CORS_ORIGINS` / `MCP_*_URL`. Remote cloud servers **cannot** access Ollama running on your personal laptop; configure a hosted inference provider (e.g., `LLM_PROVIDER=openai` with a valid `OPENAI_API_KEY` and billing credits, or another hosted OpenAI-compatible endpoint via `LLM_BASE_URL`) or a network-accessible GPU server running Ollama.
  - **Frontend:** Can be deployed to Vercel with `NEXT_PUBLIC_API_BASE_URL` pointing to the deployed FastAPI URL. Never expose secrets with `NEXT_PUBLIC_`.
