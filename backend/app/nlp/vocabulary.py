"""Local SQLite-backed Vocabulary Database for BRIDGE."""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from app.core.config import VOCAB_DB_PATH

VOCAB_CATEGORIES = [
    "Retrieval",
    "Counting",
    "Aggregation",
    "Comparison",
    "Filtering",
    "Sorting",
    "Grouping",
    "Joins",
    "Date expressions",
    "Ranking",
    "Limiting",
    "Exclusion",
    "Pattern matching",
    "Database entities",
    "Contextual phrases",
]


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _seed_entries() -> list[dict[str, Any]]:
    """Comprehensive initial vocabulary organized by canonical operation, synonyms, phrase patterns, and priority."""
    entries: list[dict[str, Any]] = []

    def add(
        term: str,
        canonical: str,
        category: str,
        synonyms: list[str] | None = None,
        patterns: list[str] | None = None,
        context_req: str = "",
        priority: int = 50,
        supported_ops: list[str] | None = None,
        entity_cats: list[str] | None = None,
        target_mapping: str = "",
    ) -> None:
        entries.append(
            {
                "term": term.lower().strip(),
                "canonical_operation": canonical,
                "category": category,
                "synonyms": synonyms or [],
                "phrase_patterns": patterns or [term.lower().strip()],
                "context_requirements": context_req,
                "priority": priority,
                "supported_operations": supported_ops or [canonical],
                "entity_categories": entity_cats or ["general"],
                "target_mapping": target_mapping or canonical,
                "is_phrase": 1 if " " in term.strip() else 0,
            }
        )

    # A. Retrieval vocabulary (SELECT)
    for word, prio in [
        ("retrieve", 60), ("get", 55), ("fetch", 58), ("find", 58), ("show", 58),
        ("display", 58), ("list", 58), ("view", 55), ("search", 55), ("access", 50),
        ("obtain", 50), ("extract", 55), ("bring", 50), ("provide", 50), ("return", 52),
        ("select", 62), ("present", 50), ("reveal", 50), ("lookup", 52), ("pull", 48),
        ("give me", 65), ("show me", 68), ("list all", 70), ("show all", 70),
        ("display all", 70), ("retrieve all", 72), ("fetch all", 70),
    ]:
        add(
            word, "SELECT", "Retrieval",
            synonyms=["retrieve", "get", "fetch", "find", "show", "display", "list", "select"],
            priority=prio,
            supported_ops=["SELECT"],
            target_mapping="SELECT",
        )

    # DISTINCT / Unique
    for term, prio in [
        ("unique", 72), ("distinct", 75), ("different", 62), ("non-duplicate", 74),
        ("without duplicates", 78), ("all unique", 80),
    ]:
        add(
            term, "DISTINCT", "Retrieval",
            synonyms=["unique", "distinct", "without duplicates"],
            priority=prio,
            supported_ops=["SELECT", "DISTINCT"],
            target_mapping="SELECT DISTINCT",
        )

    # B. Counting vocabulary (COUNT)
    for term, prio in [
        ("count", 78), ("number of", 82), ("total number", 84), ("total number of", 86),
        ("how many", 85), ("quantity", 70), ("amount of records", 84), ("total records", 84),
        ("record count", 84), ("number of entries", 84), ("count total", 85),
        ("how many records", 86), ("tally", 68), ("headcount", 74),
    ]:
        add(
            term, "COUNT", "Counting",
            synonyms=["count", "how many", "total number", "record count"],
            priority=prio,
            supported_ops=["COUNT", "GROUP_BY", "HAVING"],
            target_mapping="COUNT(*)",
        )

    # C. Aggregation vocabulary (SUM, AVG, MIN, MAX)
    for term, prio in [
        ("total", 62), ("sum", 78), ("sum of", 82), ("combined", 72), ("aggregate", 72),
        ("overall", 66), ("cumulative", 74), ("add together", 80), ("total revenue", 84),
        ("total marks", 82), ("total credits", 82),
    ]:
        add(
            term, "SUM", "Aggregation",
            synonyms=["sum", "total", "combined", "aggregate", "cumulative"],
            context_req="Requires numeric column or disambiguates to COUNT on entity",
            priority=prio,
            supported_ops=["SUM", "GROUP_BY"],
            target_mapping="SUM(column)",
        )

    for term, prio in [
        ("average", 80), ("mean", 78), ("typical value", 82), ("average score", 86),
        ("average marks", 86), ("average price", 85), ("average age", 85),
        ("calculate average", 86), ("compute average", 86), ("mean value", 84),
    ]:
        add(
            term, "AVG", "Aggregation",
            synonyms=["average", "mean", "typical value"],
            priority=prio,
            supported_ops=["AVG", "GROUP_BY", "ORDER_DESC"],
            target_mapping="AVG(column)",
        )

    # E & F. Maximum / Minimum / Ranking
    for term, prio in [
        ("maximum", 80), ("highest", 78), ("greatest", 76), ("largest", 76),
        ("most", 64), ("highest value", 84), ("maximum marks", 86), ("max marks", 86),
        ("peak", 68), ("topmost", 74),
    ]:
        add(
            term, "MAX", "Aggregation",
            synonyms=["maximum", "highest", "greatest", "largest"],
            priority=prio,
            supported_ops=["MAX", "ORDER_DESC"],
            target_mapping="MAX(column)",
        )

    for term, prio in [
        ("minimum", 80), ("lowest", 78), ("smallest", 76), ("least", 72),
        ("lowest value", 84), ("minimum marks", 86), ("min marks", 86),
    ]:
        add(
            term, "MIN", "Aggregation",
            synonyms=["minimum", "lowest", "smallest", "least"],
            priority=prio,
            supported_ops=["MIN", "ORDER_ASC"],
            target_mapping="MIN(column)",
        )

    # Ranking multi-word phrases (high priority)
    for term, can, tgt, prio in [
        ("highest scoring", "RANK_DESC", "ORDER BY marks DESC", 92),
        ("top scoring", "RANK_DESC", "ORDER BY marks DESC", 92),
        ("best performing", "RANK_DESC", "ORDER BY marks DESC", 90),
        ("highest average", "RANK_AVG_DESC", "ORDER BY AVG(column) DESC", 92),
        ("lowest scoring", "RANK_ASC", "ORDER BY marks ASC", 92),
        ("worst performing", "RANK_ASC", "ORDER BY marks ASC", 90),
        ("lowest average", "RANK_AVG_ASC", "ORDER BY AVG(column) ASC", 92),
    ]:
        add(
            term, can, "Ranking",
            synonyms=[term],
            priority=prio,
            supported_ops=["SELECT", "ORDER_BY", "LIMIT", "AVG"],
            target_mapping=tgt,
        )

    # G. Sorting vocabulary
    for term, prio in [
        ("ascending", 78), ("increasing", 74), ("lowest to highest", 86),
        ("smallest to largest", 86), ("alphabetical", 80), ("alphabetically", 82),
        ("oldest first", 84), ("earliest first", 84), ("a to z", 82), ("ordered by", 72),
        ("sorted by", 74), ("sort by", 74), ("order by", 76),
    ]:
        add(
            term, "ORDER_ASC", "Sorting",
            synonyms=["ascending", "alphabetically", "lowest to highest", "oldest first"],
            priority=prio,
            supported_ops=["ORDER_BY"],
            target_mapping="ORDER BY ASC",
        )

    for term, prio in [
        ("descending", 78), ("decreasing", 74), ("highest to lowest", 86),
        ("largest to smallest", 86), ("newest first", 84), ("latest first", 84),
        ("alphabetical reverse", 86), ("reverse alphabetical", 86), ("z to a", 82),
    ]:
        add(
            term, "ORDER_DESC", "Sorting",
            synonyms=["descending", "highest to lowest", "newest first", "reverse alphabetical"],
            priority=prio,
            supported_ops=["ORDER_BY"],
            target_mapping="ORDER BY DESC",
        )

    # H. Comparison & Filtering vocabulary
    comparisons = [
        ("greater than", "OP_GT", ">", 86),
        ("more than", "OP_GT", ">", 86),
        ("higher than", "OP_GT", ">", 86),
        ("larger than", "OP_GT", ">", 84),
        ("exceeding", "OP_GT", ">", 78),
        ("exceeds", "OP_GT", ">", 78),
        ("above", "OP_GT", ">", 76),
        ("over", "OP_GT", ">", 72),
        ("older than", "OP_GT", ">", 86),
        ("scored more than", "OP_GT", ">", 92),
        ("scored above", "OP_GT", ">", 90),
        ("less than", "OP_LT", "<", 86),
        ("fewer than", "OP_LT", "<", 86),
        ("lower than", "OP_LT", "<", 86),
        ("smaller than", "OP_LT", "<", 84),
        ("below", "OP_LT", "<", 78),
        ("under", "OP_LT", "<", 74),
        ("younger than", "OP_LT", "<", 88),
        ("scored less than", "OP_LT", "<", 92),
        ("scored below", "OP_LT", "<", 90),
        ("at least", "OP_GTE", ">=", 86),
        ("greater than or equal to", "OP_GTE", ">=", 92),
        ("minimum of", "OP_GTE", ">=", 82),
        ("at most", "OP_LTE", "<=", 86),
        ("less than or equal to", "OP_LTE", "<=", 92),
        ("up to", "OP_LTE", "<=", 78),
        ("equal to", "OP_EQ", "=", 84),
        ("equals", "OP_EQ", "=", 80),
        ("is", "OP_EQ", "=", 52),
        ("from", "OP_EQ", "=", 66),
        ("not equal to", "OP_NEQ", "!=", 88),
        ("different from", "OP_NEQ", "!=", 84),
        ("between", "OP_BETWEEN", "BETWEEN", 84),
    ]
    for term, can, tgt, prio in comparisons:
        add(
            term, can, "Comparison",
            synonyms=[term],
            priority=prio,
            supported_ops=["FILTER"],
            target_mapping=tgt,
        )

    for term, can, prio in [
        ("where", "FILTER", 60), ("whose", "FILTER", 66), ("with", "FILTER", 56),
        ("having", "HAVING", 70), ("only", "FILTER", 56), ("matching", "FILTER", 66),
        ("belonging to", "FILTER_JOIN", 74), ("who", "FILTER", 52), ("that", "FILTER", 48),
    ]:
        add(term, can, "Filtering", priority=prio, supported_ops=["FILTER", "HAVING"], target_mapping=can)

    # Exclusion & NULL checks
    for term, can, tgt, prio in [
        ("without", "IS_NULL_OR_EXCLUDE", "IS NULL / NOT EXISTS", 78),
        ("without an", "IS_NULL_OR_EXCLUDE", "IS NULL", 84),
        ("without any", "IS_NULL_OR_EXCLUDE", "LEFT JOIN + IS NULL", 88),
        ("have no", "LEFT_JOIN_NULL", "LEFT JOIN + IS NULL", 90),
        ("has no", "LEFT_JOIN_NULL", "LEFT JOIN + IS NULL", 90),
        ("who have no", "LEFT_JOIN_NULL", "LEFT JOIN + IS NULL", 94),
        ("who have never", "LEFT_JOIN_NULL", "LEFT JOIN + IS NULL", 94),
        ("never", "LEFT_JOIN_NULL", "LEFT JOIN + IS NULL", 78),
        ("no", "IS_NULL_OR_EXCLUDE", "IS NULL", 64),
        ("missing", "IS_NULL", "IS NULL", 78),
        ("empty", "IS_NULL", "IS NULL", 72),
        ("is null", "IS_NULL", "IS NULL", 88),
        ("not null", "IS_NOT_NULL", "IS NOT NULL", 88),
        ("excluding", "EXCLUDE", "!=", 80),
        ("except", "EXCLUDE", "!=", 78),
        ("not", "NEGATE", "NOT", 70),
    ]:
        add(term, can, "Exclusion", priority=prio, supported_ops=["FILTER", "LEFT_JOIN", "NULL_CHECK"], target_mapping=tgt)

    # Pattern matching
    for term, can, tgt, prio in [
        ("starts with", "LIKE_PREFIX", "LIKE 'X%'", 90),
        ("starting with", "LIKE_PREFIX", "LIKE 'X%'", 90),
        ("begins with", "LIKE_PREFIX", "LIKE 'X%'", 90),
        ("beginning with", "LIKE_PREFIX", "LIKE 'X%'", 90),
        ("ends with", "LIKE_SUFFIX", "LIKE '%X'", 90),
        ("ending with", "LIKE_SUFFIX", "LIKE '%X'", 90),
        ("containing", "LIKE_CONTAINS", "LIKE '%X%'", 84),
        ("contains", "LIKE_CONTAINS", "LIKE '%X%'", 84),
        ("including", "LIKE_CONTAINS", "LIKE '%X%'", 76),
    ]:
        add(term, can, "Pattern matching", priority=prio, supported_ops=["FILTER", "PATTERN_MATCH"], target_mapping=tgt)

    # Date expressions
    for term, can, tgt, prio in [
        ("after", "DATE_AFTER", ">", 78),
        ("since", "DATE_AFTER", ">=", 78),
        ("admitted after", "DATE_AFTER", "admission_date >", 92),
        ("enrolled after", "DATE_AFTER", "enrollment_date >", 92),
        ("before", "DATE_BEFORE", "<", 78),
        ("prior to", "DATE_BEFORE", "<", 84),
        ("admitted before", "DATE_BEFORE", "admission_date <", 92),
        ("until", "DATE_BEFORE", "<=", 76),
        ("during", "DATE_BETWEEN", "BETWEEN", 78),
        ("in year", "DATE_YEAR", "strftime('%Y', date)", 84),
    ]:
        add(term, can, "Date expressions", priority=prio, supported_ops=["FILTER", "DATE_FILTER"], target_mapping=tgt)

    # I. Grouping vocabulary
    for term, prio in [
        ("grouped by", 88), ("group by", 88), ("for each", 86), ("in each", 86),
        ("per", 76), ("by each", 84), ("according to", 82), ("broken down by", 90),
        ("distribution by", 90), ("wise", 74), ("department wise", 88),
        ("city wise", 88), ("course wise", 88), ("category wise", 88),
    ]:
        add(term, "GROUP_BY", "Grouping", priority=prio, supported_ops=["GROUP_BY", "COUNT", "AVG", "SUM"], target_mapping="GROUP BY")

    # J. Join vocabulary
    for term, prio in [
        ("related to", 78), ("associated with", 80), ("along with", 80),
        ("together with", 80), ("linked to", 78), ("matching records", 82),
        ("corresponding to", 80), ("enrolled in", 86), ("with their", 76),
    ]:
        add(term, "JOIN", "Joins", priority=prio, supported_ops=["JOIN"], target_mapping="INNER JOIN")

    # K. Limiting vocabulary
    for term, can, prio in [
        ("top", "LIMIT_TOP", 72),
        ("first", "LIMIT_FIRST", 70),
        ("last", "LIMIT_LAST", 70),
        ("limit to", "LIMIT", 84),
        ("limit", "LIMIT", 80),
        ("show only", "LIMIT", 76),
        ("maximum of", "LIMIT", 78),
        ("records", "RESULT_NOUN", 40),
        ("rows", "RESULT_NOUN", 40),
        ("entries", "RESULT_NOUN", 40),
        ("data", "RESULT_NOUN", 40),
        ("details", "RESULT_NOUN", 42),
        ("information", "RESULT_NOUN", 42),
    ]:
        add(term, can, "Limiting" if "LIMIT" in can else "Contextual phrases", priority=prio, supported_ops=["LIMIT", "SELECT"], target_mapping=can)

    # L. Database entities & column semantic aliases (schema-validated dynamically during linking!)
    entity_aliases = [
        ("student", "students", ["learner", "pupil", "scholar", "attendee", "undergraduate"]),
        ("students", "students", ["learners", "pupils", "scholars", "student records"]),
        ("learner", "students", ["learners", "student"]),
        ("learners", "students", ["students", "learners"]),
        ("department", "departments", ["dept", "faculty", "division", "branch"]),
        ("departments", "departments", ["depts", "faculties", "divisions", "branches"]),
        ("course", "courses", ["subject", "class", "module", "paper"]),
        ("courses", "courses", ["subjects", "classes", "modules"]),
        ("enrollment", "enrollments", ["registration", "enrolment", "signup"]),
        ("enrollments", "enrollments", ["registrations", "enrolments"]),
        ("mark", "marks", ["score", "grade", "point", "result"]),
        ("marks", "marks", ["scores", "grades", "points", "results"]),
        ("score", "marks", ["marks", "grade", "result"]),
        ("scores", "marks", ["marks", "grades"]),
        ("attendance", "attendance", ["presence", "attendance rate", "attendance percentage"]),
    ]
    for term, target, syns in entity_aliases:
        add(
            term, "ENTITY_ALIAS", "Database entities",
            synonyms=syns,
            priority=75,
            supported_ops=["SELECT", "JOIN", "COUNT", "GROUP_BY"],
            entity_cats=["table"],
            target_mapping=target,
        )

    column_aliases = [
        ("name", "student_name", ["full name", "title"]),
        ("names", "student_name", ["student names", "full names"]),
        ("student name", "student_name", ["learner name"]),
        ("student names", "student_name", ["learner names"]),
        ("email", "email", ["email address", "mail"]),
        ("age", "age", ["years", "years old"]),
        ("years", "age", ["age"]),
        ("gender", "gender", ["sex"]),
        ("city", "city", ["cities", "town", "location", "hometown"]),
        ("cities", "city", ["city", "locations"]),
        ("admission date", "admission_date", ["joined date", "joining date"]),
        ("admitted", "admission_date", ["joined"]),
        ("status", "status", ["state", "standing"]),
        ("building", "building", ["block", "hall"]),
        ("department head", "department_head", ["hod", "chair", "head"]),
        ("department name", "department_name", ["dept name"]),
        ("course name", "course_name", ["subject name", "class name"]),
        ("credits", "credits", ["credit hours", "points"]),
        ("grade", "grade", ["letter grade"]),
        ("examination date", "examination_date", ["exam date", "test date"]),
        ("attendance status", "attendance_status", ["presence status"]),
        ("attendance date", "attendance_date", ["session date"]),
        ("enrollment date", "enrollment_date", ["registration date"]),
        ("enrollment status", "enrollment_status", ["registration status"]),
    ]
    for term, target, syns in column_aliases:
        add(
            term, "COLUMN_ALIAS", "Database entities",
            synonyms=syns,
            priority=82 if " " in term else 70,
            supported_ops=["SELECT", "FILTER", "SORT", "GROUP_BY"],
            entity_cats=["column"],
            target_mapping=target,
        )

    # Safety / Ambiguous terms (for genuine guardrails & clarification)
    for term in ["delete", "drop", "truncate", "alter", "update", "insert", "remove all", "destroy", "wipe"]:
        add(term, "UNSAFE_ACTION", "Contextual phrases", priority=98, supported_ops=["REJECT"], target_mapping="BLOCKED_WRITE")

    for term in ["recent", "recently", "lately"]:
        add(term, "AMBIGUOUS_TIME", "Contextual phrases", priority=82, supported_ops=["CLARIFY"], target_mapping="CLARIFY_TIMEFRAME")

    return entries


class VocabularyRepository:
    """Persistent repository for BRIDGE vocabulary terms and phrases."""

    def __init__(self, db_path: Path = VOCAB_DB_PATH) -> None:
        self.db_path = db_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()
        self.seed_defaults_if_empty()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path))
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self) -> None:
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS vocabulary_entries (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    term TEXT NOT NULL UNIQUE,
                    canonical_operation TEXT NOT NULL,
                    category TEXT NOT NULL,
                    synonyms_json TEXT NOT NULL DEFAULT '[]',
                    phrase_patterns_json TEXT NOT NULL DEFAULT '[]',
                    context_requirements TEXT NOT NULL DEFAULT '',
                    priority INTEGER NOT NULL DEFAULT 50,
                    supported_operations_json TEXT NOT NULL DEFAULT '[]',
                    entity_categories_json TEXT NOT NULL DEFAULT '[]',
                    target_mapping TEXT NOT NULL DEFAULT '',
                    is_phrase INTEGER NOT NULL DEFAULT 0,
                    is_builtin INTEGER NOT NULL DEFAULT 1,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE INDEX IF NOT EXISTS idx_vocab_term ON vocabulary_entries(term);
                CREATE INDEX IF NOT EXISTS idx_vocab_category ON vocabulary_entries(category);
                CREATE INDEX IF NOT EXISTS idx_vocab_canonical ON vocabulary_entries(canonical_operation);
                """
            )

    def seed_defaults_if_empty(self) -> int:
        with self._connect() as conn:
            count = conn.execute("SELECT COUNT(*) AS c FROM vocabulary_entries").fetchone()["c"]
            if count > 0:
                return 0
            now = _now_iso()
            seeded = _seed_entries()
            for item in seeded:
                conn.execute(
                    """
                    INSERT OR IGNORE INTO vocabulary_entries (
                        term, canonical_operation, category, synonyms_json,
                        phrase_patterns_json, context_requirements, priority,
                        supported_operations_json, entity_categories_json,
                        target_mapping, is_phrase, is_builtin, created_at, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, ?, ?)
                    """,
                    (
                        item["term"],
                        item["canonical_operation"],
                        item["category"],
                        json.dumps(item["synonyms"]),
                        json.dumps(item["phrase_patterns"]),
                        item["context_requirements"],
                        item["priority"],
                        json.dumps(item["supported_operations"]),
                        json.dumps(item["entity_categories"]),
                        item["target_mapping"],
                        item["is_phrase"],
                        now,
                        now,
                    ),
                )
            conn.commit()
            return len(seeded)

    def _hydrate(self, row: sqlite3.Row) -> dict[str, Any]:
        return {
            "id": row["id"],
            "term": row["term"],
            "canonical_operation": row["canonical_operation"],
            "category": row["category"],
            "synonyms": json.loads(row["synonyms_json"] or "[]"),
            "phrase_patterns": json.loads(row["phrase_patterns_json"] or "[]"),
            "context_requirements": row["context_requirements"],
            "priority": row["priority"],
            "supported_operations": json.loads(row["supported_operations_json"] or "[]"),
            "entity_categories": json.loads(row["entity_categories_json"] or "[]"),
            "target_mapping": row["target_mapping"],
            "is_phrase": bool(row["is_phrase"]),
            "is_builtin": bool(row["is_builtin"]),
            "created_at": row["created_at"],
            "updated_at": row["updated_at"],
        }

    def list_entries(self, search: str | None = None, category: str | None = None) -> list[dict[str, Any]]:
        sql = "SELECT * FROM vocabulary_entries WHERE 1=1"
        params: list[Any] = []
        if category and category.lower() != "all":
            sql += " AND category = ?"
            params.append(category)
        if search:
            sql += " AND (term LIKE ? OR canonical_operation LIKE ? OR target_mapping LIKE ? OR synonyms_json LIKE ?)"
            pat = f"%{search.strip()}%"
            params.extend([pat, pat, pat, pat])
        sql += " ORDER BY priority DESC, is_phrase DESC, term ASC"
        with self._connect() as conn:
            rows = conn.execute(sql, params).fetchall()
            return [self._hydrate(r) for r in rows]

    def get_stats(self) -> dict[str, Any]:
        with self._connect() as conn:
            total = conn.execute("SELECT COUNT(*) AS c FROM vocabulary_entries").fetchone()["c"]
            phrases = conn.execute("SELECT COUNT(*) AS c FROM vocabulary_entries WHERE is_phrase = 1").fetchone()["c"]
            cat_rows = conn.execute(
                "SELECT category, COUNT(*) AS count FROM vocabulary_entries GROUP BY category ORDER BY count DESC"
            ).fetchall()
            op_rows = conn.execute(
                "SELECT canonical_operation, COUNT(*) AS count FROM vocabulary_entries GROUP BY canonical_operation ORDER BY count DESC"
            ).fetchall()
            all_rows = conn.execute("SELECT synonyms_json FROM vocabulary_entries").fetchall()
            syn_count = sum(len(json.loads(r["synonyms_json"] or "[]")) for r in all_rows)
            return {
                "total_entries": total,
                "phrase_entries": phrases,
                "single_word_entries": total - phrases,
                "total_synonym_links": syn_count,
                "categories": [{"category": r["category"], "count": r["count"]} for r in cat_rows],
                "operations": [{"operation": r["canonical_operation"], "count": r["count"]} for r in op_rows],
                "available_categories": VOCAB_CATEGORIES,
            }

    def detect_conflicts(self, term: str, canonical_operation: str, exclude_id: int | None = None) -> list[dict[str, Any]]:
        normalized = term.lower().strip()
        conflicts: list[dict[str, Any]] = []
        with self._connect() as conn:
            rows = conn.execute("SELECT * FROM vocabulary_entries").fetchall()
            for r in rows:
                if exclude_id is not None and r["id"] == exclude_id:
                    continue
                if r["term"] == normalized:
                    conflicts.append(
                        {
                            "type": "duplicate_term",
                            "existing_id": r["id"],
                            "existing_term": r["term"],
                            "existing_operation": r["canonical_operation"],
                            "message": f"Exact term '{normalized}' already exists under operation '{r['canonical_operation']}'.",
                        }
                    )
                else:
                    syns = [s.lower() for s in json.loads(r["synonyms_json"] or "[]")]
                    if normalized in syns and r["canonical_operation"] != canonical_operation:
                        conflicts.append(
                            {
                                "type": "synonym_conflict",
                                "existing_id": r["id"],
                                "existing_term": r["term"],
                                "existing_operation": r["canonical_operation"],
                                "message": f"Term '{normalized}' appears as a synonym of '{r['term']}' ({r['canonical_operation']}).",
                            }
                        )
        return conflicts

    def create_entry(self, payload: dict[str, Any]) -> dict[str, Any]:
        term = payload["term"].lower().strip()
        if not term:
            raise ValueError("Vocabulary term cannot be empty.")
        conflicts = self.detect_conflicts(term, payload["canonical_operation"])
        dup = [c for c in conflicts if c["type"] == "duplicate_term"]
        if dup:
            raise ValueError(dup[0]["message"])

        now = _now_iso()
        synonyms = [s.strip().lower() for s in payload.get("synonyms", []) if s.strip()]
        patterns = [p.strip().lower() for p in payload.get("phrase_patterns", [term]) if p.strip()]
        is_phrase = 1 if " " in term else 0
        with self._connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO vocabulary_entries (
                    term, canonical_operation, category, synonyms_json,
                    phrase_patterns_json, context_requirements, priority,
                    supported_operations_json, entity_categories_json,
                    target_mapping, is_phrase, is_builtin, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, ?, ?)
                """,
                (
                    term,
                    payload["canonical_operation"],
                    payload["category"],
                    json.dumps(synonyms),
                    json.dumps(patterns),
                    payload.get("context_requirements", ""),
                    int(payload.get("priority", 75 if is_phrase else 60)),
                    json.dumps(payload.get("supported_operations", [payload["canonical_operation"]])),
                    json.dumps(payload.get("entity_categories", ["custom"])),
                    payload.get("target_mapping", payload["canonical_operation"]),
                    is_phrase,
                    now,
                    now,
                ),
            )
            conn.commit()
            row = conn.execute("SELECT * FROM vocabulary_entries WHERE id = ?", (cur.lastrowid,)).fetchone()
            return self._hydrate(row)

    def update_entry(self, entry_id: int, payload: dict[str, Any]) -> dict[str, Any] | None:
        with self._connect() as conn:
            existing = conn.execute("SELECT * FROM vocabulary_entries WHERE id = ?", (entry_id,)).fetchone()
            if not existing:
                return None
            term = payload.get("term", existing["term"]).lower().strip()
            canonical = payload.get("canonical_operation", existing["canonical_operation"])
            conflicts = self.detect_conflicts(term, canonical, exclude_id=entry_id)
            dup = [c for c in conflicts if c["type"] == "duplicate_term"]
            if dup:
                raise ValueError(dup[0]["message"])

            synonyms = payload.get("synonyms", json.loads(existing["synonyms_json"]))
            patterns = payload.get("phrase_patterns", json.loads(existing["phrase_patterns_json"]))
            supported = payload.get("supported_operations", json.loads(existing["supported_operations_json"]))
            ent_cats = payload.get("entity_categories", json.loads(existing["entity_categories_json"]))
            is_phrase = 1 if " " in term else 0
            now = _now_iso()

            conn.execute(
                """
                UPDATE vocabulary_entries
                SET term = ?, canonical_operation = ?, category = ?, synonyms_json = ?,
                    phrase_patterns_json = ?, context_requirements = ?, priority = ?,
                    supported_operations_json = ?, entity_categories_json = ?,
                    target_mapping = ?, is_phrase = ?, updated_at = ?
                WHERE id = ?
                """,
                (
                    term,
                    canonical,
                    payload.get("category", existing["category"]),
                    json.dumps([s.strip().lower() for s in synonyms if str(s).strip()]),
                    json.dumps([p.strip().lower() for p in patterns if str(p).strip()]),
                    payload.get("context_requirements", existing["context_requirements"]),
                    int(payload.get("priority", existing["priority"])),
                    json.dumps(supported),
                    json.dumps(ent_cats),
                    payload.get("target_mapping", existing["target_mapping"]),
                    is_phrase,
                    now,
                    entry_id,
                ),
            )
            conn.commit()
            row = conn.execute("SELECT * FROM vocabulary_entries WHERE id = ?", (entry_id,)).fetchone()
            return self._hydrate(row)

    def delete_entry(self, entry_id: int) -> bool:
        with self._connect() as conn:
            cur = conn.execute("DELETE FROM vocabulary_entries WHERE id = ?", (entry_id,))
            conn.commit()
            return cur.rowcount > 0

    def bulk_import(self, entries: list[dict[str, Any]], overwrite: bool = False) -> dict[str, int]:
        inserted = 0
        updated = 0
        skipped = 0
        now = _now_iso()
        with self._connect() as conn:
            for item in entries:
                term = str(item.get("term", "")).lower().strip()
                if not term:
                    skipped += 1
                    continue
                existing = conn.execute("SELECT id FROM vocabulary_entries WHERE term = ?", (term,)).fetchone()
                is_phrase = 1 if " " in term else 0
                if existing:
                    if not overwrite:
                        skipped += 1
                        continue
                    conn.execute(
                        """
                        UPDATE vocabulary_entries
                        SET canonical_operation = ?, category = ?, synonyms_json = ?,
                            phrase_patterns_json = ?, context_requirements = ?, priority = ?,
                            supported_operations_json = ?, entity_categories_json = ?,
                            target_mapping = ?, is_phrase = ?, updated_at = ?
                        WHERE id = ?
                        """,
                        (
                            item["canonical_operation"],
                            item.get("category", "Contextual phrases"),
                            json.dumps(item.get("synonyms", [])),
                            json.dumps(item.get("phrase_patterns", [term])),
                            item.get("context_requirements", ""),
                            int(item.get("priority", 60)),
                            json.dumps(item.get("supported_operations", [item["canonical_operation"]])),
                            json.dumps(item.get("entity_categories", ["custom"])),
                            item.get("target_mapping", item["canonical_operation"]),
                            is_phrase,
                            now,
                            existing["id"],
                        ),
                    )
                    updated += 1
                else:
                    conn.execute(
                        """
                        INSERT INTO vocabulary_entries (
                            term, canonical_operation, category, synonyms_json,
                            phrase_patterns_json, context_requirements, priority,
                            supported_operations_json, entity_categories_json,
                            target_mapping, is_phrase, is_builtin, created_at, updated_at
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, ?, ?)
                        """,
                        (
                            term,
                            item["canonical_operation"],
                            item.get("category", "Contextual phrases"),
                            json.dumps(item.get("synonyms", [])),
                            json.dumps(item.get("phrase_patterns", [term])),
                            item.get("context_requirements", ""),
                            int(item.get("priority", 60)),
                            json.dumps(item.get("supported_operations", [item["canonical_operation"]])),
                            json.dumps(item.get("entity_categories", ["custom"])),
                            item.get("target_mapping", item["canonical_operation"]),
                            is_phrase,
                            now,
                            now,
                        ),
                    )
                    inserted += 1
            conn.commit()
        return {"inserted": inserted, "updated": updated, "skipped": skipped}

    def export_all(self) -> list[dict[str, Any]]:
        return self.list_entries()
