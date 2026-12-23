from pathlib import Path
import os

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
ENV_PATH = BASE_DIR / ".env"

# Load backend/.env reliably regardless of current working directory.
# Existing environment variables still take precedence (override=False).
if ENV_PATH.exists():
    load_dotenv(dotenv_path=ENV_PATH, override=False)
else:
    load_dotenv(override=False)

DATABASE_URL = os.getenv("DATABASE_URL")
if not DATABASE_URL:
    raise ValueError(
        "DATABASE_URL is missing. Configure it in backend/.env or environment variables."
    )

JWT_SECRET_KEY = os.getenv("JWT_SECRET_KEY")
if not JWT_SECRET_KEY:
    raise ValueError(
        "JWT_SECRET_KEY is missing. Configure it in backend/.env or environment variables."
    )

JWT_ALGORITHM = os.getenv("JWT_ALGORITHM", "HS256")
ACCESS_TOKEN_EXPIRE_MINUTES = int(
    os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "1440")
)

# LLM provider configuration: "auto" | "ollama" | "openai"
# - "ollama": local Ollama OpenAI-compatible endpoint (no OPENAI_API_KEY required)
# - "openai": OpenAI API (requires OPENAI_API_KEY)
# - "auto": uses OpenAI when OPENAI_API_KEY is set, otherwise defaults to Ollama
LLM_PROVIDER = os.getenv("LLM_PROVIDER", "auto").strip().lower()
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY") or os.getenv("LLM_API_KEY") or ""
LLM_MODEL = os.getenv("LLM_MODEL", "gpt-4.1-mini")
LLM_BASE_URL = os.getenv("LLM_BASE_URL") or None

OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434/v1").strip()
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "qwen2.5:3b").strip()
OLLAMA_API_KEY = os.getenv("OLLAMA_API_KEY", "ollama").strip() or "ollama"
LLM_TIMEOUT_SECONDS = float(os.getenv("LLM_TIMEOUT_SECONDS", "120"))


def resolve_llm_settings(
    provider_override: str | None = None,
    model_override: str | None = None,
) -> dict[str, str | None]:
    """Resolve active LLM provider, base URL, model, and API key dynamically."""
    raw_provider = (
        provider_override
        if provider_override is not None
        else os.getenv("LLM_PROVIDER", LLM_PROVIDER)
    )
    requested = (raw_provider or "auto").strip().lower()

    openai_key = (
        os.getenv("OPENAI_API_KEY")
        or os.getenv("LLM_API_KEY")
        or ""
    ).strip()

    if requested == "auto":
        provider = "openai" if openai_key else "ollama"
    elif requested in ("ollama", "openai"):
        provider = requested
    else:
        raise ValueError(
            f"Unsupported LLM_PROVIDER '{requested}'. Use 'ollama', 'openai', or 'auto'."
        )

    if provider == "ollama":
        base_url = (os.getenv("OLLAMA_BASE_URL", OLLAMA_BASE_URL) or "").strip()
        if base_url and not base_url.rstrip("/").endswith("/v1"):
            base_url = f"{base_url.rstrip('/')}/v1"
        model = (
            model_override
            or os.getenv("OLLAMA_MODEL", OLLAMA_MODEL)
            or "qwen2.5:3b"
        ).strip()
        api_key = (os.getenv("OLLAMA_API_KEY", OLLAMA_API_KEY) or "ollama").strip()
        return {
            "provider": "ollama",
            "base_url": base_url or "http://localhost:11434/v1",
            "model": model,
            "api_key": api_key,
        }

    # OpenAI provider (optional)
    return {
        "provider": "openai",
        "base_url": os.getenv("LLM_BASE_URL") or None,
        "model": (model_override or os.getenv("LLM_MODEL", LLM_MODEL) or "gpt-4.1-mini").strip(),
        "api_key": openai_key,
    }

# CORS configuration (comma-separated list of allowed origins)
_raw_origins = os.getenv(
    "CORS_ORIGINS",
    "http://localhost:3000,http://127.0.0.1:3000",
)
CORS_ORIGINS = [
    origin.strip()
    for origin in _raw_origins.split(",")
    if origin.strip()
]

# Commerce & safety rules (authoritative server-side constants)
ORDER_HIGH_VALUE_THRESHOLD = int(os.getenv("ORDER_HIGH_VALUE_THRESHOLD", "2000"))
ORDER_CONFIRMATION_TTL_MINUTES = int(
    os.getenv("ORDER_CONFIRMATION_TTL_MINUTES", "15")
)
ORDER_DELIVERY_FEE = int(os.getenv("ORDER_DELIVERY_FEE", "40"))
ORDER_TAX_RATE = float(os.getenv("ORDER_TAX_RATE", "0.05"))
MAX_ITEM_QUANTITY = 99

# Deterministic order lifecycle timing (seconds since placed_at)
# PLACED: 0..29s | ACCEPTED: 30..89s | PREPARING: 90..179s
# OUT_FOR_DELIVERY: 180..299s | DELIVERED: >=300s
# Cancellation allowed only while status is PLACED or ACCEPTED (< 90s).
LIFECYCLE_ACCEPTED_SECONDS = int(os.getenv("LIFECYCLE_ACCEPTED_SECONDS", "30"))
LIFECYCLE_PREPARING_SECONDS = int(os.getenv("LIFECYCLE_PREPARING_SECONDS", "90"))
LIFECYCLE_OUT_FOR_DELIVERY_SECONDS = int(
    os.getenv("LIFECYCLE_OUT_FOR_DELIVERY_SECONDS", "180")
)
LIFECYCLE_DELIVERED_SECONDS = int(os.getenv("LIFECYCLE_DELIVERED_SECONDS", "300"))

# Internal MCP endpoint used by Genie AI Agent
MCP_SERVER_URL = os.getenv("MCP_SERVER_URL", "http://127.0.0.1:8000/mcp")
MCP_PUBLIC_URL = os.getenv("MCP_PUBLIC_URL", MCP_SERVER_URL)
MCP_ISSUER_URL = os.getenv("MCP_ISSUER_URL", "http://127.0.0.1:8000")
