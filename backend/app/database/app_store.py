"""Local SQLite persistence for BRIDGE application state, history, saved queries, settings, and evaluations."""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from app.core.config import APP_DB_PATH, DEFAULT_RESULT_LIMIT, SAMPLE_DB_PATH


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class AppStore:
    """Manages local persistence in bridge_app.db."""

    def __init__(self, db_path: Path = APP_DB_PATH) -> None:
        self.db_path = db_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path))
        conn.row_factory = sqlite3.Row
        return conn

    def _init_schema(self) -> None:
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS settings (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS query_history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    original_input TEXT NOT NULL,
                    tokenized_sentence TEXT NOT NULL,
                    matched_vocabulary TEXT NOT NULL,
                    structured_interpretation TEXT NOT NULL,
                    generated_sql TEXT NOT NULL,
                    validation_status TEXT NOT NULL,
                    execution_status TEXT NOT NULL,
                    execution_duration_ms REAL NOT NULL DEFAULT 0.0,
                    nlp_duration_ms REAL NOT NULL DEFAULT 0.0,
                    row_count INTEGER NOT NULL DEFAULT 0,
                    confidence_score REAL NOT NULL DEFAULT 0.0,
                    error_message TEXT,
                    database_name TEXT NOT NULL,
                    timings_json TEXT NOT NULL DEFAULT '{}',
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS saved_queries (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    title TEXT NOT NULL,
                    description TEXT NOT NULL DEFAULT '',
                    category TEXT NOT NULL DEFAULT 'General',
                    natural_language TEXT NOT NULL,
                    sql_query TEXT NOT NULL,
                    database_name TEXT NOT NULL DEFAULT 'sample_database.db',
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS evaluation_runs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    run_at TEXT NOT NULL,
                    database_name TEXT NOT NULL,
                    total_cases INTEGER NOT NULL,
                    executed_cases INTEGER NOT NULL,
                    metrics_json TEXT NOT NULL,
                    results_json TEXT NOT NULL
                );
                """
            )
            defaults = {
                "default_limit": str(DEFAULT_RESULT_LIMIT),
                "confidence_threshold": "0.48",
                "fuzzy_threshold": "82",
                "query_timeout_ms": "5000",
                "auto_execute": "true",
                "active_db_path": str(SAMPLE_DB_PATH),
                "active_db_name": SAMPLE_DB_PATH.name,
            }
            now = utc_now_iso()
            for k, v in defaults.items():
                conn.execute(
                    "INSERT OR IGNORE INTO settings (key, value, updated_at) VALUES (?, ?, ?)",
                    (k, v, now),
                )
            conn.commit()

    def get_settings(self) -> dict[str, str]:
        with self._connect() as conn:
            rows = conn.execute("SELECT key, value FROM settings").fetchall()
            return {row["key"]: row["value"] for row in rows}

    def update_settings(self, updates: dict[str, Any]) -> dict[str, str]:
        now = utc_now_iso()
        with self._connect() as conn:
            for k, v in updates.items():
                conn.execute(
                    """
                    INSERT INTO settings (key, value, updated_at) VALUES (?, ?, ?)
                    ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = excluded.updated_at
                    """,
                    (str(k), str(v), now),
                )
            conn.commit()
        return self.get_settings()

    def add_history(self, entry: dict[str, Any]) -> int:
        with self._connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO query_history (
                    original_input, tokenized_sentence, matched_vocabulary,
                    structured_interpretation, generated_sql, validation_status,
                    execution_status, execution_duration_ms, nlp_duration_ms,
                    row_count, confidence_score, error_message, database_name,
                    timings_json, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    entry["original_input"],
                    json.dumps(entry.get("tokenized_sentence", [])),
                    json.dumps(entry.get("matched_vocabulary", [])),
                    json.dumps(entry.get("structured_interpretation", {})),
                    entry.get("generated_sql", ""),
                    entry.get("validation_status", "unknown"),
                    entry.get("execution_status", "not_executed"),
                    float(entry.get("execution_duration_ms", 0.0)),
                    float(entry.get("nlp_duration_ms", 0.0)),
                    int(entry.get("row_count", 0)),
                    float(entry.get("confidence_score", 0.0)),
                    entry.get("error_message"),
                    entry.get("database_name", ""),
                    json.dumps(entry.get("timings", {})),
                    entry.get("created_at") or utc_now_iso(),
                ),
            )
            conn.commit()
            return int(cur.lastrowid)

    def list_history(self, limit: int = 200, search: str | None = None, status: str | None = None) -> list[dict[str, Any]]:
        sql = "SELECT * FROM query_history WHERE 1=1"
        params: list[Any] = []
        if search:
            sql += " AND (original_input LIKE ? OR generated_sql LIKE ?)"
            pattern = f"%{search}%"
            params.extend([pattern, pattern])
        if status and status != "all":
            sql += " AND execution_status = ?"
            params.append(status)
        sql += " ORDER BY id DESC LIMIT ?"
        params.append(limit)
        with self._connect() as conn:
            rows = conn.execute(sql, params).fetchall()
            return [self._hydrate_history(r) for r in rows]

    def clear_history(self) -> int:
        with self._connect() as conn:
            cur = conn.execute("DELETE FROM query_history")
            conn.commit()
            return cur.rowcount

    def _hydrate_history(self, row: sqlite3.Row) -> dict[str, Any]:
        return {
            "id": row["id"],
            "original_input": row["original_input"],
            "tokenized_sentence": json.loads(row["tokenized_sentence"]),
            "matched_vocabulary": json.loads(row["matched_vocabulary"]),
            "structured_interpretation": json.loads(row["structured_interpretation"]),
            "generated_sql": row["generated_sql"],
            "validation_status": row["validation_status"],
            "execution_status": row["execution_status"],
            "execution_duration_ms": row["execution_duration_ms"],
            "nlp_duration_ms": row["nlp_duration_ms"],
            "row_count": row["row_count"],
            "confidence_score": row["confidence_score"],
            "error_message": row["error_message"],
            "database_name": row["database_name"],
            "timings": json.loads(row["timings_json"] or "{}"),
            "created_at": row["created_at"],
        }

    def get_query_stats(self) -> dict[str, Any]:
        with self._connect() as conn:
            rows = conn.execute("SELECT * FROM query_history ORDER BY id DESC").fetchall()
            total = len(rows)
            if total == 0:
                return {
                    "total_queries": 0,
                    "successful_queries": 0,
                    "failed_queries": 0,
                    "clarification_queries": 0,
                    "avg_execution_time_ms": 0.0,
                    "avg_interpretation_time_ms": 0.0,
                    "most_recent_query": None,
                    "success_rate": 0.0,
                }
            successful = sum(1 for r in rows if r["execution_status"] == "success")
            failed = sum(1 for r in rows if r["execution_status"] in {"error", "rejected"})
            clarify = sum(1 for r in rows if r["execution_status"] == "clarification_required")
            exec_times = [r["execution_duration_ms"] for r in rows if r["execution_status"] == "success"]
            nlp_times = [r["nlp_duration_ms"] for r in rows if r["nlp_duration_ms"] > 0]
            return {
                "total_queries": total,
                "successful_queries": successful,
                "failed_queries": failed,
                "clarification_queries": clarify,
                "avg_execution_time_ms": round(sum(exec_times) / len(exec_times), 3) if exec_times else 0.0,
                "avg_interpretation_time_ms": round(sum(nlp_times) / len(nlp_times), 3) if nlp_times else 0.0,
                "most_recent_query": rows[0]["original_input"],
                "success_rate": round((successful / total) * 100.0, 2) if total else 0.0,
            }

    def list_saved_queries(self) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute("SELECT * FROM saved_queries ORDER BY updated_at DESC, id DESC").fetchall()
            return [dict(r) for r in rows]

    def create_saved_query(self, payload: dict[str, Any]) -> dict[str, Any]:
        now = utc_now_iso()
        with self._connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO saved_queries (title, description, category, natural_language, sql_query, database_name, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    payload["title"],
                    payload.get("description", ""),
                    payload.get("category", "General"),
                    payload["natural_language"],
                    payload["sql_query"],
                    payload.get("database_name", "sample_database.db"),
                    now,
                    now,
                ),
            )
            conn.commit()
            row = conn.execute("SELECT * FROM saved_queries WHERE id = ?", (cur.lastrowid,)).fetchone()
            return dict(row)

    def update_saved_query(self, query_id: int, payload: dict[str, Any]) -> dict[str, Any] | None:
        now = utc_now_iso()
        with self._connect() as conn:
            existing = conn.execute("SELECT * FROM saved_queries WHERE id = ?", (query_id,)).fetchone()
            if not existing:
                return None
            conn.execute(
                """
                UPDATE saved_queries
                SET title = ?, description = ?, category = ?, natural_language = ?, sql_query = ?, updated_at = ?
                WHERE id = ?
                """,
                (
                    payload.get("title", existing["title"]),
                    payload.get("description", existing["description"]),
                    payload.get("category", existing["category"]),
                    payload.get("natural_language", existing["natural_language"]),
                    payload.get("sql_query", existing["sql_query"]),
                    now,
                    query_id,
                ),
            )
            conn.commit()
            row = conn.execute("SELECT * FROM saved_queries WHERE id = ?", (query_id,)).fetchone()
            return dict(row)

    def delete_saved_query(self, query_id: int) -> bool:
        with self._connect() as conn:
            cur = conn.execute("DELETE FROM saved_queries WHERE id = ?", (query_id,))
            conn.commit()
            return cur.rowcount > 0

    def save_evaluation_run(self, database_name: str, total_cases: int, executed_cases: int, metrics: dict[str, Any], results: list[dict[str, Any]]) -> dict[str, Any]:
        now = utc_now_iso()
        with self._connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO evaluation_runs (run_at, database_name, total_cases, executed_cases, metrics_json, results_json)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (now, database_name, total_cases, executed_cases, json.dumps(metrics), json.dumps(results)),
            )
            conn.commit()
            return {
                "id": cur.lastrowid,
                "run_at": now,
                "database_name": database_name,
                "total_cases": total_cases,
                "executed_cases": executed_cases,
                "metrics": metrics,
                "results": results,
            }

    def get_latest_evaluation_run(self) -> dict[str, Any] | None:
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM evaluation_runs ORDER BY id DESC LIMIT 1").fetchone()
            if not row:
                return None
            return {
                "id": row["id"],
                "run_at": row["run_at"],
                "database_name": row["database_name"],
                "total_cases": row["total_cases"],
                "executed_cases": row["executed_cases"],
                "metrics": json.loads(row["metrics_json"]),
                "results": json.loads(row["results_json"]),
            }
