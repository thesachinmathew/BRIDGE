"""Application configuration for BRIDGE supporting local development and Vercel serverless runtime."""

from __future__ import annotations

import os
import shutil
from pathlib import Path

# Resolve relative to backend/ so imports work identically when backend/ is the Vercel service root
BACKEND_DIR = Path(__file__).resolve().parents[2]
BASE_DIR = BACKEND_DIR.parent
SEED_DATA_DIR = BACKEND_DIR / "data"

IS_VERCEL = bool(
    os.environ.get("VERCEL")
    or os.environ.get("VERCEL_ENV")
    or os.environ.get("VERCEL_REGION")
)

_runtime_override = os.environ.get("BRIDGE_RUNTIME_DIR", "").strip()
if _runtime_override:
    DATA_DIR = Path(_runtime_override)
    UPLOADS_DIR = DATA_DIR / "uploads"
elif IS_VERCEL:
    DATA_DIR = Path("/tmp/bridge-data")
    UPLOADS_DIR = DATA_DIR / "uploads"
else:
    local_root_data = BASE_DIR / "data"
    DATA_DIR = local_root_data if local_root_data.exists() else SEED_DATA_DIR
    UPLOADS_DIR = BACKEND_DIR / "uploads"

SAMPLE_DB_PATH = DATA_DIR / "sample_database.db"
VOCAB_DB_PATH = DATA_DIR / "vocabulary.db"
APP_DB_PATH = DATA_DIR / "bridge_app.db"
EVALUATION_CASES_PATH = DATA_DIR / "evaluation_cases.json"

DEFAULT_RESULT_LIMIT = 100
MAX_RESULT_LIMIT = 1000
QUERY_TIMEOUT_SECONDS = 5.0
CONFIDENCE_THRESHOLD = 0.48
MAX_UPLOAD_SIZE_BYTES = 15 * 1024 * 1024  # 15 MB

ENGINE_NAME = "Rule-Based Natural Language Processing and Deterministic SQL Generation Engine"
ENGINE_VERSION = "1.0.0"

# Security & CORS configuration (no hardcoded secrets)
ADMIN_TOKEN = os.environ.get("BRIDGE_ADMIN_TOKEN", "").strip()
_demo_env = os.environ.get("BRIDGE_DEMO_READONLY", "").strip().lower()
if _demo_env in {"1", "true", "yes"}:
    DEMO_READONLY = True
elif _demo_env in {"0", "false", "no"}:
    DEMO_READONLY = False
else:
    # Default to protected demonstration mode on Vercel when no ADMIN_TOKEN is configured
    DEMO_READONLY = IS_VERCEL and not bool(ADMIN_TOKEN)


def get_allowed_origins() -> list[str]:
    """Return allowed CORS origins from environment and deployment host metadata."""
    origins: list[str] = [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:4173",
        "http://127.0.0.1:4173",
    ]
    extra = os.environ.get("BRIDGE_ALLOWED_ORIGINS", "")
    for item in extra.split(","):
        cleaned = item.strip().rstrip("/")
        if cleaned and cleaned not in origins:
            origins.append(cleaned)
    for host_var in ("VERCEL_URL", "VERCEL_BRANCH_URL", "VERCEL_PROJECT_PRODUCTION_URL"):
        host = os.environ.get(host_var, "").strip()
        if host:
            origin = host if host.startswith("http") else f"https://{host}"
            origin = origin.rstrip("/")
            if origin not in origins:
                origins.append(origin)
    return origins


def ensure_runtime_assets() -> dict[str, str]:
    """Ensure writable runtime directories exist and copy packaged seed assets when needed."""
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    UPLOADS_DIR.mkdir(parents=True, exist_ok=True)

    status: dict[str, str] = {}
    for asset_name in ("sample_database.db", "vocabulary.db", "evaluation_cases.json"):
        target = DATA_DIR / asset_name
        seed = SEED_DATA_DIR / asset_name
        if target.exists():
            status[asset_name] = "present"
            continue
        if seed.exists() and seed.resolve() != target.resolve():
            shutil.copy2(seed, target)
            status[asset_name] = "copied_from_seed"
        else:
            status[asset_name] = "missing"
    return status
