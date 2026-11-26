"""FastAPI application factory and middleware configuration for ForgeAI."""

from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

from forge.api.manager import execution_manager
from forge.api.models import HealthResponse
from forge.api.routes.artifacts import router as artifacts_router
from forge.api.routes.chat import router as chat_router
from forge.api.routes.runs import router as runs_router
from forge.core.config import settings


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Reconcile interrupted runs and expired drafts on server startup."""
    execution_manager.reconcile_startup_state()
    yield


app = FastAPI(
    title="ForgeAI Reviewer Engine API",
    description="Minimal REST API exposing factory lifecycle, real artifact inspection, and live agent chat.",
    version="1.1.0",
    lifespan=lifespan,
)


@app.middleware("http")
async def add_security_headers(request: Request, call_next):
    """Attach standard HTTP security headers across all API responses."""
    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    response.headers.setdefault("Cache-Control", "no-store")
    return response


# Locked CORS configuration driven strictly by CORS_ORIGINS (never wildcard with credentials)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "X-Forge-Token"],
)

# Health endpoint
@app.get("/api/health", response_model=HealthResponse, tags=["health"])
async def health_check() -> HealthResponse:
    """Service health check returning online status."""
    return HealthResponse(
        status="online",
        service="ForgeAI Reviewer Engine REST API",
        version="1.0.0",
    )

# Mount core routers
app.include_router(runs_router, prefix="/api", tags=["runs"])
app.include_router(artifacts_router, prefix="/api", tags=["artifacts"])
app.include_router(chat_router, prefix="/api", tags=["chat"])
