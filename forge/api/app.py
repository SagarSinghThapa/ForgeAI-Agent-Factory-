"""FastAPI application factory and middleware configuration for ForgeAI."""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from forge.api.models import HealthResponse
from forge.api.routes.artifacts import router as artifacts_router
from forge.api.routes.chat import router as chat_router
from forge.api.routes.runs import router as runs_router

app = FastAPI(
    title="ForgeAI Reviewer Engine API",
    description="Minimal REST API exposing factory lifecycle, real artifact inspection, and live agent chat.",
    version="1.0.0",
)

# CORS configuration allowing local Next.js frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        "http://localhost:3001",
        "http://127.0.0.1:3001",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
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
