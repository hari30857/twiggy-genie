
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.routers import auth, evaluation, profile
from app.mcp.server import mcp


@asynccontextmanager
async def lifespan(app: FastAPI):
    async with mcp.session_manager.run():
        yield


app = FastAPI(
    title="Twiggy Genie API",
    description="AI-powered food ordering platform",
    version="1.0.0",
    lifespan=lifespan,
)


# Existing API routes
app.include_router(auth.router)
app.include_router(evaluation.router)
app.include_router(profile.router)


# Health check
@app.get("/")
def home():
    return {"message": "Twiggy Genie API is running"}


@app.get("/health")
def health():
    return {"status": "healthy"}


# MCP endpoint
app.mount(
    "/",
    mcp.streamable_http_app(
        stateless_http=True,
        json_response=True,
    ),
)
