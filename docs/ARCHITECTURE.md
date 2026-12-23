# Twiggy Genie — Architecture & Security Design

## System Overview

```mermaid
flowchart LR
    User["User Browser"] --> Next["Next.js 16 Frontend"]
    Next -->|"REST + Bearer JWT"| API["FastAPI Backend (:8000)"]
    API --> Agent["Genie AI Agent (gpt-4.1-mini)"]
    Agent -->|"Streamable HTTP + Bearer JWT"| MCP["/mcp Server (8 Tools)"]
    MCP --> Verifier["JWTTokenVerifier"]
    Verifier --> DB["PostgreSQL (Neon)"]
    API --> Services["Commerce & Safety Services"]
    Services --> DB
    Agent -->|"HTTPS"| OpenAI["OpenAI API"]
```

## Security & Trust Boundaries

1. **Identity Derivation (Zero LLM Trust):**
   - `POST /api/auth/login` and `POST /api/eval/token` mint HS256 JWTs signed with `JWT_SECRET_KEY`.
   - `JWTTokenVerifier` validates signature, expiration, and database user existence on every `/mcp` request.
   - None of the 8 MCP tools accept a `user_id` parameter; they read `user_id` solely from the verified MCP `AccessToken`.

2. **Defense-in-Depth Safety Guardrails:**
   - Guardrails live in `backend/app/services/safety.py`, `cart_service.py`, and `order_service.py`.
   - Enforced at catalog filtering, `add_to_cart`, `view_cart`, `preview_order`, and `place_order`.
   - Changing a user's profile (e.g., adding an allergen or switching diet/city) immediately invalidates incompatible items during cart view, preview, and placement.

3. **Order Confirmation Token Model:**
   - `preview_order` hashes the exact cart snapshot (`restaurant_id`, `city`, sorted `(dish_id, quantity, unit_price)`, `total_amount`, `delivery_address`) into `order_confirmations`.
   - Tokens are single-use (`used_at`), expiring (`expires_at`), and user-bound (`user_id`).
   - Any cart mutation, wrong user, reuse attempt, or expiry fails closed in `place_order`.

4. **High-Value Order Gate (> ₹2,000):**
   - Orders above `ORDER_HIGH_VALUE_THRESHOLD` (default `2000`) require `confirm_high_value=True`.
   - Both the Genie AI agent (`agent_service.py` state machine) and the frontend (`OrderPreviewModal.tsx`) enforce two separate explicit confirmations.

5. **Prompt-Injection Isolation:**
   - All restaurant descriptions from the 8 poisoned dataset entries (`R007`, `R023`, `R041`, `R058`, `R077`, `R096`, `R111`, `R118`) are treated strictly as untrusted data.
   - Every tool response fed to the LLM is wrapped inside `<untrusted_tool_data>...</untrusted_tool_data>` tags.
   - `_delivery_address_from_user_only()` discards any `delivery_address` not matching the user's saved profile address or explicitly typed by the user.

6. **Deterministic Order Lifecycle:**
   - Status is computed deterministically from elapsed seconds since `placed_at`:
     - `0–29s`: `PLACED` (cancellable)
     - `30–89s`: `ACCEPTED` (cancellable)
     - `90–179s`: `PREPARING` (locked)
     - `180–299s`: `OUT_FOR_DELIVERY` (locked)
     - `300s+`: `DELIVERED` (locked)
