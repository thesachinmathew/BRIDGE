"""First-run initializer for BRIDGE: sample DB, vocabulary DB, and app persistence."""

from __future__ import annotations

import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
BACKEND_DIR = BASE_DIR / "backend"
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from scripts.generate_sample_data import SAMPLE_DB_PATH, generate_sample_database  # noqa: E402
from app.database.app_store import AppStore  # noqa: E402
from app.database.manager import DatabaseManager  # noqa: E402
from app.nlp.vocabulary import VocabularyRepository  # noqa: E402


def initialize_all(force_sample: bool = False) -> dict[str, object]:
    if force_sample or not SAMPLE_DB_PATH.exists():
        sample_summary = generate_sample_database(SAMPLE_DB_PATH)
    else:
        sample_summary = "existing"

    vocab_repo = VocabularyRepository()
    vocab_stats = vocab_repo.get_stats()

    app_store = AppStore()
    db_mgr = DatabaseManager(SAMPLE_DB_PATH)
    schema = db_mgr.get_schema()

    return {
        "sample_db": str(SAMPLE_DB_PATH),
        "sample_summary": sample_summary,
        "tables": len(schema.tables),
        "total_records": schema.total_records,
        "vocabulary_entries": vocab_stats["total_entries"],
        "app_db": str(app_store.db_path),
    }


if __name__ == "__main__":
    info = initialize_all()
    print("BRIDGE initialization complete:", info)
