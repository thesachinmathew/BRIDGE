"""FastAPI application entrypoint for BRIDGE."""

from __future__ import annotations

import sys
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

# Ensure backend directory is on sys.path when launched from repo root or backend/
BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.api.routes import router  # noqa: E402
from app.core.config import ENGINE_NAME, ENGINE_VERSION, get_allowed_origins  # noqa: E402

app = FastAPI(
    title="BRIDGE API",
    description=f"Local Natural Language to SQL Database Query Platform ({ENGINE_NAME})",
    version=ENGINE_VERSION,
    docs_url="/api/docs",
    redoc_url="/api/redoc",
    openapi_url="/api/openapi.json",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=get_allowed_origins(),
    allow_credentials=False,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type", "Authorization", "X-Bridge-Admin-Token"],
)


@app.exception_handler(Exception)
async def sanitized_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    """Prevent leaking internal stack traces or filesystem paths to API clients."""
    return JSONResponse(
        status_code=500,
        content={"detail": "An internal processing error occurred."},
    )


app.include_router(router)


@app.get("/api")
def api_root() -> dict[str, str]:
    return {
        "application": "BRIDGE",
        "engine": ENGINE_NAME,
        "docs": "/api/docs",
        "redoc": "/api/redoc",
        "openapi": "/api/openapi.json",
        "health": "/api/health",
    }
