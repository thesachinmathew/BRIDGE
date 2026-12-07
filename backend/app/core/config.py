"""Application configuration for BRIDGE."""

from __future__ import annotations

from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[3]
BACKEND_DIR = BASE_DIR / "backend"
DATA_DIR = BASE_DIR / "data"
UPLOADS_DIR = BACKEND_DIR / "uploads"

SAMPLE_DB_PATH = DATA_DIR / "sample_database.db"
VOCAB_DB_PATH = DATA_DIR / "vocabulary.db"
APP_DB_PATH = DATA_DIR / "bridge_app.db"
EVALUATION_CASES_PATH = DATA_DIR / "evaluation_cases.json"

DEFAULT_RESULT_LIMIT = 100
MAX_RESULT_LIMIT = 1000
QUERY_TIMEOUT_SECONDS = 5.0
CONFIDENCE_THRESHOLD = 0.48

ENGINE_NAME = "Rule-Based Natural Language Processing and Deterministic SQL Generation Engine"
ENGINE_VERSION = "1.0.0"
