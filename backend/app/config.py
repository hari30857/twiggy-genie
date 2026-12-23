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

# LLM configuration: OPENAI_API_KEY is primary; LLM_API_KEY is an optional alias.
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY") or os.getenv("LLM_API_KEY") or ""
LLM_MODEL = os.getenv("LLM_MODEL", "gpt-4.1-mini")
LLM_BASE_URL = os.getenv("LLM_BASE_URL") or None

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
