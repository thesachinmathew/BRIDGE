"""First-run initializer for BRIDGE: sample DB, vocabulary DB, evaluation cases, and app persistence."""

from __future__ import annotations

import shutil
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
BACKEND_DIR = BASE_DIR / "backend"
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from scripts.generate_sample_data import (  # noqa: E402
    BACKEND_DATA_DIR,
    ROOT_DATA_DIR,
    SAMPLE_DB_PATH as SEED_SAMPLE_DB_PATH,
    sync_sample_database,
)
from app.core.config import EVALUATION_CASES_PATH, SAMPLE_DB_PATH, VOCAB_DB_PATH, ensure_runtime_assets  # noqa: E402
from app.database.app_store import AppStore  # noqa: E402
from app.database.manager import DatabaseManager  # noqa: E402
from app.nlp.vocabulary import VocabularyRepository  # noqa: E402


def initialize_all(force_sample: bool = False) -> dict[str, object]:
    """Initialize canonical packaged seed assets in backend/data/ and sync local data/."""
    BACKEND_DATA_DIR.mkdir(parents=True, exist_ok=True)
    ROOT_DATA_DIR.mkdir(parents=True, exist_ok=True)

    if force_sample or not SEED_SAMPLE_DB_PATH.exists() or not SAMPLE_DB_PATH.exists():
        sync_sample_database()
        sample_summary = "generated"
    else:
        sample_summary = "existing"

    # Keep evaluation_cases.json packaged in backend/data/ from canonical root data/
    root_eval = ROOT_DATA_DIR / "evaluation_cases.json"
    seed_eval = BACKEND_DATA_DIR / "evaluation_cases.json"
    if root_eval.exists() and (not seed_eval.exists() or force_sample):
        shutil.copy2(root_eval, seed_eval)
    elif seed_eval.exists() and not root_eval.exists():
        shutil.copy2(seed_eval, root_eval)

    # Ensure vocabulary.db is seeded in both runtime DATA_DIR and backend/data/
    seed_vocab_path = BACKEND_DATA_DIR / "vocabulary.db"
    VocabularyRepository(seed_vocab_path)
    if VOCAB_DB_PATH.resolve() != seed_vocab_path.resolve() and not VOCAB_DB_PATH.exists():
        shutil.copy2(seed_vocab_path, VOCAB_DB_PATH)

    ensure_runtime_assets()

    vocab_repo = VocabularyRepository(VOCAB_DB_PATH)
    vocab_stats = vocab_repo.get_stats()

    app_store = AppStore()
    db_mgr = DatabaseManager(SAMPLE_DB_PATH)
    schema = db_mgr.get_schema()

    return {
        "sample_db": str(SAMPLE_DB_PATH),
        "seed_sample_db": str(SEED_SAMPLE_DB_PATH),
        "sample_summary": sample_summary,
        "tables": len(schema.tables),
        "total_records": schema.total_records,
        "vocabulary_entries": vocab_stats["total_entries"],
        "evaluation_cases_ready": EVALUATION_CASES_PATH.exists(),
        "app_db": str(app_store.db_path),
    }


if __name__ == "__main__":
    info = initialize_all()
    print("BRIDGE initialization complete:", info)
