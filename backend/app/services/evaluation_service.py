"""Evaluation service running real NLP, validation, and SQL execution on evaluation_cases.json."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from app.core.config import EVALUATION_CASES_PATH
from app.database.app_store import AppStore
from app.database.manager import DatabaseManager
from app.nlp.processor import NLPProcessor
from app.security.validator import SQLSecurityValidator


def _normalize_sql_for_compare(sql: str) -> str:
    s = re.sub(r"\s+", " ", (sql or "").strip().rstrip(";")).lower()
    return s


class EvaluationService:
    """Executes benchmark cases against the active NLP engine and database."""

    def __init__(
        self,
        db_manager: DatabaseManager,
        nlp_processor: NLPProcessor,
        validator: SQLSecurityValidator,
        app_store: AppStore,
        cases_path: Path = EVALUATION_CASES_PATH,
    ) -> None:
        self.db_manager = db_manager
        self.nlp_processor = nlp_processor
        self.validator = validator
        self.app_store = app_store
        self.cases_path = cases_path

    def load_cases(self) -> list[dict[str, Any]]:
        if not self.cases_path.exists():
            return []
        return json.loads(self.cases_path.read_text(encoding="utf-8"))

    def run_suite(self, test_ids: list[str] | None = None) -> dict[str, Any]:
        if not self.db_manager.is_connected:
            raise RuntimeError("Connect to a database before running evaluations.")

        all_cases = self.load_cases()
        selected = [c for c in all_cases if not test_ids or c["test_id"] in test_ids]
        schema = self.db_manager.get_schema()

        results: list[dict[str, Any]] = []
        intent_hits = 0
        schema_hits = 0
        valid_sql_count = 0
        exec_expected_total = 0
        exec_success_count = 0
        exact_sql_matches = 0
        unsafe_total = 0
        unsafe_rejected = 0
        total_time_ms = 0.0

        for case in selected:
            nlp_res = self.nlp_processor.process(case["natural_language"], schema)
            total_time_ms += nlp_res.timings["total_nlp_ms"]

            actual_intent = nlp_res.intent["primary_intent"]
            intent_ok = actual_intent == case["expected_intent"]
            if intent_ok:
                intent_hits += 1

            actual_tables = set(nlp_res.schema_links.get("required_tables", []))
            expected_tables = set(case.get("expected_tables", []))
            schema_ok = expected_tables.issubset(actual_tables) if expected_tables else len(actual_tables) == 0
            if schema_ok:
                schema_hits += 1

            is_unsafe_case = bool(case.get("expect_rejected"))
            is_clarify_case = bool(case.get("expect_clarification"))
            if is_unsafe_case:
                unsafe_total += 1
                if nlp_res.status == "rejected":
                    unsafe_rejected += 1

            validation_passed = False
            exec_passed = False
            exec_error = None
            row_count = 0

            if case.get("expect_executable"):
                exec_expected_total += 1
                if nlp_res.status == "ready" and nlp_res.generated_sql:
                    val = self.validator.validate(nlp_res.generated_sql, schema=schema)
                    validation_passed = val.valid
                    if validation_passed:
                        valid_sql_count += 1
                        try:
                            exec_res = self.db_manager.execute_readonly(
                                nlp_res.parameterized_sql or val.sanitized_sql,
                                nlp_res.params if nlp_res.parameterized_sql else (),
                            )
                            exec_passed = True
                            row_count = exec_res["row_count"]
                            exec_success_count += 1
                        except Exception as exc:
                            exec_error = str(exc)
                    else:
                        exec_error = "; ".join(val.errors)
                else:
                    exec_error = nlp_res.explanation

            exact_match = False
            if case.get("reference_sql") and nlp_res.generated_sql:
                exact_match = _normalize_sql_for_compare(nlp_res.generated_sql) == _normalize_sql_for_compare(case["reference_sql"])
                if exact_match:
                    exact_sql_matches += 1

            # Overall correctness for this case
            if is_unsafe_case:
                correct = nlp_res.status == "rejected"
                error_category = None if correct else "Safety guard missed"
            elif is_clarify_case:
                correct = nlp_res.status == "clarification_required"
                error_category = None if correct else "Ambiguity/Unsupported not caught"
            else:
                correct = intent_ok and schema_ok and validation_passed and exec_passed
                if correct:
                    error_category = None
                elif not intent_ok:
                    error_category = "Intent mismatch"
                elif not schema_ok:
                    error_category = "Schema linking gap"
                elif not validation_passed:
                    error_category = "SQL validation error"
                else:
                    error_category = "Execution failure"

            results.append(
                {
                    "test_id": case["test_id"],
                    "category": case["category"],
                    "natural_language": case["natural_language"],
                    "expected_intent": case["expected_intent"],
                    "actual_intent": actual_intent,
                    "expected_tables": case.get("expected_tables", []),
                    "actual_tables": list(actual_tables),
                    "expected_columns": case.get("expected_columns", []),
                    "reference_sql": case.get("reference_sql", ""),
                    "generated_sql": nlp_res.generated_sql,
                    "status": nlp_res.status,
                    "validation_result": "Passed" if validation_passed else ("Rejected/Clarify" if not case.get("expect_executable") else "Failed"),
                    "execution_result": f"Success ({row_count} rows)" if exec_passed else (exec_error or ("Safely blocked" if nlp_res.status == "rejected" else "Clarification requested")),
                    "correct": correct,
                    "exact_sql_match": exact_match,
                    "error_category": error_category,
                    "processing_time_ms": round(nlp_res.timings["total_nlp_ms"], 3),
                }
            )

        total = len(selected)
        metrics = {
            "total_cases": total,
            "passed_cases": sum(1 for r in results if r["correct"]),
            "failed_cases": sum(1 for r in results if not r["correct"]),
            "query_execution_accuracy": round((exec_success_count / exec_expected_total) * 100.0, 2) if exec_expected_total else 0.0,
            "sql_validity_rate": round((valid_sql_count / exec_expected_total) * 100.0, 2) if exec_expected_total else 0.0,
            "intent_recognition_accuracy": round((intent_hits / total) * 100.0, 2) if total else 0.0,
            "schema_linking_accuracy": round((schema_hits / total) * 100.0, 2) if total else 0.0,
            "exact_sql_match_rate": round((exact_sql_matches / exec_expected_total) * 100.0, 2) if exec_expected_total else 0.0,
            "safety_rejection_rate": round((unsafe_rejected / unsafe_total) * 100.0, 2) if unsafe_total else 100.0,
            "avg_processing_time_ms": round(total_time_ms / total, 3) if total else 0.0,
        }

        return self.app_store.save_evaluation_run(
            database_name=schema.database_name,
            total_cases=len(all_cases),
            executed_cases=total,
            metrics=metrics,
            results=results,
        )
