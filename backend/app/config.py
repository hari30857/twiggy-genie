from pathlib import Path
from urllib.parse import urlparse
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

ENVIRONMENT = (os.getenv("ENVIRONMENT") or os.getenv("APP_ENV") or "development").strip().lower()
IS_PRODUCTION = ENVIRONMENT in ("production", "prod")


def _is_localhost_url(url: str) -> bool:
    host = (urlparse(url).hostname or "").strip().lower()
    return host in ("localhost", "127.0.0.1", "::1")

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

# CORS configuration (comma-separated list of exact allowed origins; wildcards rejected)
def parse_cors_origins(raw_origins: str) -> list[str]:
    origins: list[str] = []
    seen: set[str] = set()
    for entry in raw_origins.split(","):
        cleaned = entry.strip().rstrip("/")
        if not cleaned or "*" in cleaned:
            continue
        if cleaned not in seen:
            seen.add(cleaned)
            origins.append(cleaned)
    if not origins:
        raise ValueError(
            "CORS_ORIGINS must contain at least one valid non-wildcard origin."
        )
    return origins


_raw_origins = os.getenv("CORS_ORIGINS")
if IS_PRODUCTION:
    if not _raw_origins or not _raw_origins.strip():
        raise ValueError("CORS_ORIGINS must be explicitly configured in production.")
else:
    _raw_origins = _raw_origins or "http://localhost:3000,http://127.0.0.1:3000"
CORS_ORIGINS = parse_cors_origins(_raw_origins)
if IS_PRODUCTION and any(_is_localhost_url(o) for o in CORS_ORIGINS):
    raise ValueError("CORS_ORIGINS must not contain localhost origins in production.")
CORS_ALLOW_CREDENTIALS = False
CORS_ALLOW_METHODS = ["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"]
CORS_ALLOW_HEADERS = ["Authorization", "Content-Type"]
CORS_EXPOSE_HEADERS = ["Retry-After"]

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
_raw_mcp_public_url = os.getenv("MCP_PUBLIC_URL")
_raw_mcp_issuer_url = os.getenv("MCP_ISSUER_URL")
if IS_PRODUCTION:
    if not _raw_mcp_public_url or not _raw_mcp_public_url.strip():
        raise ValueError("MCP_PUBLIC_URL must be explicitly configured in production.")
    if not _raw_mcp_issuer_url or not _raw_mcp_issuer_url.strip():
        raise ValueError("MCP_ISSUER_URL must be explicitly configured in production.")
    MCP_PUBLIC_URL = _raw_mcp_public_url.strip()
    MCP_ISSUER_URL = _raw_mcp_issuer_url.strip()
    if _is_localhost_url(MCP_PUBLIC_URL):
        raise ValueError("MCP_PUBLIC_URL must not point to localhost in production.")
    if _is_localhost_url(MCP_ISSUER_URL):
        raise ValueError("MCP_ISSUER_URL must not point to localhost in production.")
else:
    MCP_PUBLIC_URL = (_raw_mcp_public_url or MCP_SERVER_URL).strip()
    MCP_ISSUER_URL = (_raw_mcp_issuer_url or "http://127.0.0.1:8000").strip()

# Normalized JWT issuer and audience configuration
MCP_RESOURCE_URL = MCP_PUBLIC_URL.strip().rstrip("/")
JWT_ISSUER = (os.getenv("JWT_ISSUER") or MCP_ISSUER_URL).strip().rstrip("/")
JWT_API_AUDIENCE = os.getenv("JWT_API_AUDIENCE", "twiggy-genie-api").strip()
if not MCP_RESOURCE_URL:
    raise ValueError("MCP_PUBLIC_URL / MCP_RESOURCE_URL must not be empty.")
if not JWT_ISSUER:
    raise ValueError("JWT_ISSUER / MCP_ISSUER_URL must not be empty.")
if JWT_ISSUER != MCP_ISSUER_URL.strip().rstrip("/"):
    raise ValueError(
        "JWT_ISSUER must match MCP_ISSUER_URL to keep REST and MCP issuer validation consistent."
    )
if not JWT_API_AUDIENCE:
    raise ValueError("JWT_API_AUDIENCE must not be empty.")

# Evaluation endpoint controls (disabled and fail-closed by default in production)
ENABLE_EVAL_ENDPOINT = os.getenv("ENABLE_EVAL_ENDPOINT", "false").strip().lower() in (
    "1",
    "true",
    "yes",
)
EVAL_API_KEY = os.getenv("EVAL_API_KEY", "").strip()

# API rate limiting (in-memory sliding window per worker process)
RATE_LIMIT_ENABLED = os.getenv("RATE_LIMIT_ENABLED", "true").strip().lower() in (
    "1",
    "true",
    "yes",
)
TRUST_PROXY_HEADERS = os.getenv("TRUST_PROXY_HEADERS", "false").strip().lower() in (
    "1",
    "true",
    "yes",
)
TRUSTED_PROXY_COUNT = max(1, int(os.getenv("TRUSTED_PROXY_COUNT", "1")))

# HttpOnly session cookie, CSRF, and short-lived MCP token settings
AUTH_COOKIE_NAME = os.getenv("AUTH_COOKIE_NAME", "twiggy_session").strip() or "twiggy_session"
_raw_cookie_secure = os.getenv("AUTH_COOKIE_SECURE")
if _raw_cookie_secure is None:
    AUTH_COOKIE_SECURE = IS_PRODUCTION
else:
    AUTH_COOKIE_SECURE = _raw_cookie_secure.strip().lower() in ("1", "true", "yes")
if IS_PRODUCTION and not AUTH_COOKIE_SECURE:
    raise ValueError("AUTH_COOKIE_SECURE must be true when ENVIRONMENT=production.")

AUTH_COOKIE_SAMESITE = os.getenv("AUTH_COOKIE_SAMESITE", "lax").strip().lower()
if AUTH_COOKIE_SAMESITE not in ("lax", "strict"):
    raise ValueError("AUTH_COOKIE_SAMESITE must be 'lax' or 'strict'.")

AUTH_COOKIE_MAX_AGE = ACCESS_TOKEN_EXPIRE_MINUTES * 60
CSRF_HEADER_NAME = os.getenv("CSRF_HEADER_NAME", "X-Requested-With").strip() or "X-Requested-With"
CSRF_HEADER_VALUE = os.getenv("CSRF_HEADER_VALUE", "TwiggyGenie").strip() or "TwiggyGenie"

# Short-lived MCP-only token lifetime (clamped strictly to 2-5 minutes)
MCP_TOKEN_EXPIRE_MINUTES = int(os.getenv("MCP_TOKEN_EXPIRE_MINUTES", "5"))
if not (2 <= MCP_TOKEN_EXPIRE_MINUTES <= 5):
    raise ValueError("MCP_TOKEN_EXPIRE_MINUTES must be between 2 and 5 minutes.")
