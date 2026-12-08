"""Service container wiring together BRIDGE backend components."""

from __future__ import annotations

from pathlib import Path

from app.core.config import SAMPLE_DB_PATH, ensure_runtime_assets
from app.database.app_store import AppStore
from app.database.manager import DatabaseManager
from app.nlp.processor import NLPProcessor
from app.nlp.vocabulary import VocabularyRepository
from app.security.validator import SQLSecurityValidator
from app.services.evaluation_service import EvaluationService


class ServiceContainer:
    """Singleton service container initialized safely for local or serverless runtime."""

    def __init__(self) -> None:
        ensure_runtime_assets()
        self.app_store = AppStore()
        settings = self.app_store.get_settings()
        saved_db = Path(settings.get("active_db_path", str(SAMPLE_DB_PATH)))
        initial_db = saved_db if saved_db.exists() else (SAMPLE_DB_PATH if SAMPLE_DB_PATH.exists() else None)
        self.db_manager = DatabaseManager(initial_db_path=initial_db)
        self.vocab_repo = VocabularyRepository()
        self.nlp_processor = NLPProcessor(self.vocab_repo)
        self.validator = SQLSecurityValidator()
        self.evaluation_service = EvaluationService(
            db_manager=self.db_manager,
            nlp_processor=self.nlp_processor,
            validator=self.validator,
            app_store=self.app_store,
        )


container = ServiceContainer()
