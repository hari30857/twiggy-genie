from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import (
    CORS_ALLOW_CREDENTIALS,
    CORS_ALLOW_HEADERS,
    CORS_ALLOW_METHODS,
    CORS_EXPOSE_HEADERS,
    CORS_ORIGINS,
)
from app.mcp.server import mcp, transport_security
from app.routers import auth, cart, chat, evaluation, orders, profile, restaurants


@asynccontextmanager
async def lifespan(app: FastAPI):
    async with mcp.session_manager.run():
        yield


app = FastAPI(
    title="Twiggy Genie API",
    description="AI-powered food ordering platform with authenticated MCP server",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=CORS_ALLOW_CREDENTIALS,
    allow_methods=CORS_ALLOW_METHODS,
    allow_headers=CORS_ALLOW_HEADERS,
    expose_headers=CORS_EXPOSE_HEADERS,
)

# API routes
app.include_router(auth.router)
app.include_router(evaluation.router)
app.include_router(profile.router)
app.include_router(restaurants.router)
app.include_router(cart.router)
app.include_router(orders.router)
app.include_router(chat.router)


@app.get("/")
def home():
    return {"message": "Twiggy Genie API is running", "mcp_endpoint": "/mcp"}


@app.get("/health")
def health():
    return {"status": "healthy"}


# MCP Streamable HTTP endpoint (stateless JSON mode at /mcp)
app.mount(
    "/",
    mcp.streamable_http_app(
        stateless_http=True,
        json_response=True,
        transport_security=transport_security,
    ),
)
