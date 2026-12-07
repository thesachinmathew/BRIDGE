"""FastAPI application entrypoint for BRIDGE."""

from __future__ import annotations

import sys
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

# Ensure backend directory is on sys.path when launched from repo root or backend/
BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.api.routes import router  # noqa: E402
from app.core.config import ENGINE_NAME, ENGINE_VERSION  # noqa: E402

app = FastAPI(
    title="BRIDGE API",
    description=f"Local Natural Language to SQL Database Query Platform ({ENGINE_NAME})",
    version=ENGINE_VERSION,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(router)


@app.get("/")
def root() -> dict[str, str]:
    return {
        "application": "BRIDGE",
        "engine": ENGINE_NAME,
        "docs": "/docs",
        "health": "/api/health",
    }
