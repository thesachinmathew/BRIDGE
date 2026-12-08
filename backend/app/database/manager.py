"""Dynamic SQLite database manager, schema inspector, and read-only query executor."""

from __future__ import annotations

import re
import sqlite3
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any
from urllib.parse import quote

from app.core.config import MAX_UPLOAD_SIZE_BYTES, QUERY_TIMEOUT_SECONDS, SAMPLE_DB_PATH, UPLOADS_DIR


@dataclass
class ColumnInfo:
    name: str
    data_type: str
    notnull: bool
    default_value: Any
    is_primary_key: bool
    is_foreign_key: bool = False
    references_table: str | None = None
    references_column: str | None = None


@dataclass
class ForeignKeyInfo:
    from_table: str
    from_column: str
    to_table: str
    to_column: str


@dataclass
class IndexInfo:
    name: str
    unique: bool
    columns: list[str]


@dataclass
class TableSchema:
    name: str
    row_count: int
    columns: list[ColumnInfo]
    primary_keys: list[str]
    foreign_keys: list[ForeignKeyInfo]
    indexes: list[IndexInfo]
    categorical_values: dict[str, list[str]] = field(default_factory=dict)


@dataclass
class DatabaseSchema:
    database_name: str
    database_path: str
    tables: dict[str, TableSchema]
    relationships: list[ForeignKeyInfo]
    total_records: int

    def to_dict(self) -> dict[str, Any]:
        return {
            "database_name": self.database_name,
            "table_count": len(self.tables),
            "total_records": self.total_records,
            "tables": [
                {
                    "name": t.name,
                    "row_count": t.row_count,
                    "primary_keys": t.primary_keys,
                    "columns": [
                        {
                            "name": c.name,
                            "data_type": c.data_type,
                            "notnull": c.notnull,
                            "default_value": c.default_value,
                            "is_primary_key": c.is_primary_key,
                            "is_foreign_key": c.is_foreign_key,
                            "references_table": c.references_table,
                            "references_column": c.references_column,
                        }
                        for c in t.columns
                    ],
                    "foreign_keys": [
                        {
                            "from_table": fk.from_table,
                            "from_column": fk.from_column,
                            "to_table": fk.to_table,
                            "to_column": fk.to_column,
                        }
                        for fk in t.foreign_keys
                    ],
                    "indexes": [
                        {"name": idx.name, "unique": idx.unique, "columns": idx.columns}
                        for idx in t.indexes
                    ],
                }
                for t in self.tables.values()
            ],
            "relationships": [
                {
                    "from_table": fk.from_table,
                    "from_column": fk.from_column,
                    "to_table": fk.to_table,
                    "to_column": fk.to_column,
                    "cardinality": "many-to-one",
                }
                for fk in self.relationships
            ],
        }


class DatabaseManager:
    """Manages active SQLite connections, uploads, dynamic schema inspection, and safe execution."""

    def __init__(self, initial_db_path: Path | None = SAMPLE_DB_PATH) -> None:
        UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
        self.active_db_path: Path | None = None
        self._schema_cache: DatabaseSchema | None = None
        if initial_db_path and initial_db_path.exists():
            self.connect(initial_db_path)

    @property
    def is_connected(self) -> bool:
        return self.active_db_path is not None and self.active_db_path.exists()

    @property
    def active_database_name(self) -> str | None:
        return self.active_db_path.name if self.is_connected and self.active_db_path else None

    def validate_sqlite_file(self, file_path: Path) -> None:
        if not file_path.exists() or not file_path.is_file():
            raise ValueError("Database file does not exist.")
        if file_path.stat().st_size < 100:
            raise ValueError("File is too small to be a valid SQLite database.")
        with file_path.open("rb") as fh:
            header = fh.read(16)
        if header != b"SQLite format 3\x00":
            raise ValueError("Invalid file header: not a SQLite 3 database.")
        conn = self._open_readonly(file_path)
        try:
            res = conn.execute("PRAGMA quick_check").fetchone()
            if not res or res[0] != "ok":
                raise ValueError("SQLite integrity check failed.")
            tables = conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
            ).fetchall()
            if not tables:
                raise ValueError("Database contains no user tables.")
        finally:
            conn.close()

    def _open_readonly(self, db_path: Path) -> sqlite3.Connection:
        resolved = db_path.resolve()
        uri = f"file:{quote(resolved.as_posix())}?mode=ro"
        conn = sqlite3.connect(uri, uri=True, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA query_only = ON;")
        return conn

    def connect(self, db_path: Path) -> DatabaseSchema:
        self.validate_sqlite_file(db_path)
        self.active_db_path = db_path.resolve()
        self._schema_cache = None
        return self.get_schema(refresh=True)

    def disconnect(self) -> None:
        self.active_db_path = None
        self._schema_cache = None

    def list_available_databases(self) -> list[dict[str, Any]]:
        candidates: list[Path] = []
        if SAMPLE_DB_PATH.exists():
            candidates.append(SAMPLE_DB_PATH)
        if UPLOADS_DIR.exists():
            for p in sorted(UPLOADS_DIR.glob("*.db")) + sorted(UPLOADS_DIR.glob("*.sqlite")) + sorted(UPLOADS_DIR.glob("*.sqlite3")):
                if p not in candidates:
                    candidates.append(p)

        items = []
        for path in candidates:
            try:
                conn = self._open_readonly(path)
                tables = conn.execute(
                    "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
                ).fetchall()
                conn.close()
                is_sample = path.resolve() == SAMPLE_DB_PATH.resolve()
                items.append(
                    {
                        "name": path.name,
                        "path": "sample" if is_sample else f"upload:{path.name}",
                        "size_bytes": path.stat().st_size,
                        "table_count": len(tables),
                        "is_sample": is_sample,
                        "is_active": self.is_connected and self.active_db_path == path.resolve(),
                    }
                )
            except Exception:
                continue
        return items

    def resolve_database_identifier(self, identifier: str) -> Path:
        """Resolve a safe database identifier ('sample' or 'upload:<name>') without exposing arbitrary paths."""
        raw = (identifier or "").strip()
        if raw in {"sample", SAMPLE_DB_PATH.name}:
            return SAMPLE_DB_PATH
        name = raw.removeprefix("upload:")
        if not name or "/" in name or "\\" in name or ".." in name:
            raise ValueError("Invalid database identifier.")
        candidate = (UPLOADS_DIR / name).resolve()
        if candidate.parent != UPLOADS_DIR.resolve() or not candidate.exists():
            raise ValueError(f"Database '{name}' was not found in available databases.")
        return candidate

    def save_uploaded_database(self, filename: str, raw_bytes: bytes) -> Path:
        if len(raw_bytes) > MAX_UPLOAD_SIZE_BYTES:
            raise ValueError(f"Uploaded file exceeds maximum allowed size ({MAX_UPLOAD_SIZE_BYTES // (1024 * 1024)} MB).")
        safe_name = re.sub(r"[^a-zA-Z0-9_.-]+", "_", Path(filename).name)
        if not safe_name.endswith((".db", ".sqlite", ".sqlite3")):
            safe_name += ".db"
        UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
        target = UPLOADS_DIR / safe_name
        target.write_bytes(raw_bytes)
        try:
            self.validate_sqlite_file(target)
        except Exception:
            if target.exists():
                target.unlink()
            raise
        return target

    def get_schema(self, refresh: bool = False) -> DatabaseSchema:
        if not self.is_connected or not self.active_db_path:
            raise RuntimeError("No active database connection.")
        if self._schema_cache is not None and not refresh:
            return self._schema_cache

        conn = self._open_readonly(self.active_db_path)
        try:
            table_rows = conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name"
            ).fetchall()

            tables: dict[str, TableSchema] = {}
            relationships: list[ForeignKeyInfo] = []
            total_records = 0

            for tr in table_rows:
                tname = tr["name"]
                safe_tname = tname.replace('"', '""')
                count_row = conn.execute(f'SELECT COUNT(*) AS c FROM "{safe_tname}"').fetchone()
                row_count = int(count_row["c"]) if count_row else 0
                total_records += row_count

                fk_rows = conn.execute(f'PRAGMA foreign_key_list("{safe_tname}")').fetchall()
                fks: list[ForeignKeyInfo] = []
                fk_by_col: dict[str, ForeignKeyInfo] = {}
                for fk in fk_rows:
                    info = ForeignKeyInfo(
                        from_table=tname,
                        from_column=fk["from"],
                        to_table=fk["table"],
                        to_column=fk["to"],
                    )
                    fks.append(info)
                    fk_by_col[fk["from"]] = info
                    relationships.append(info)

                col_rows = conn.execute(f'PRAGMA table_info("{safe_tname}")').fetchall()
                columns: list[ColumnInfo] = []
                pks: list[str] = []
                categorical_values: dict[str, list[str]] = {}

                for col in col_rows:
                    cname = col["name"]
                    is_pk = bool(col["pk"])
                    if is_pk:
                        pks.append(cname)
                    fk_ref = fk_by_col.get(cname)
                    col_info = ColumnInfo(
                        name=cname,
                        data_type=(col["type"] or "TEXT").upper(),
                        notnull=bool(col["notnull"]),
                        default_value=col["dflt_value"],
                        is_primary_key=is_pk,
                        is_foreign_key=fk_ref is not None,
                        references_table=fk_ref.to_table if fk_ref else None,
                        references_column=fk_ref.to_column if fk_ref else None,
                    )
                    columns.append(col_info)

                    # Extract small distinct value list for text columns to support schema-aware literal matching
                    if "TEXT" in col_info.data_type or "CHAR" in col_info.data_type or "VARCHAR" in col_info.data_type:
                        safe_cname = cname.replace('"', '""')
                        try:
                            distinct_rows = conn.execute(
                                f'SELECT DISTINCT "{safe_cname}" AS v FROM "{safe_tname}" WHERE "{safe_cname}" IS NOT NULL LIMIT 35'
                            ).fetchall()
                            vals = [str(r["v"]) for r in distinct_rows if r["v"] is not None and len(str(r["v"])) <= 60]
                            if 1 <= len(vals) <= 30:
                                categorical_values[cname] = vals
                        except sqlite3.Error:
                            pass

                idx_rows = conn.execute(f'PRAGMA index_list("{safe_tname}")').fetchall()
                indexes: list[IndexInfo] = []
                for idx in idx_rows:
                    iname = idx["name"]
                    safe_iname = iname.replace('"', '""')
                    idx_cols_rows = conn.execute(f'PRAGMA index_info("{safe_iname}")').fetchall()
                    idx_cols = [r["name"] for r in idx_cols_rows if r["name"]]
                    indexes.append(IndexInfo(name=iname, unique=bool(idx["unique"]), columns=idx_cols))

                tables[tname] = TableSchema(
                    name=tname,
                    row_count=row_count,
                    columns=columns,
                    primary_keys=pks,
                    foreign_keys=fks,
                    indexes=indexes,
                    categorical_values=categorical_values,
                )

            schema = DatabaseSchema(
                database_name=self.active_db_path.name,
                database_path=str(self.active_db_path),
                tables=tables,
                relationships=relationships,
                total_records=total_records,
            )
            self._schema_cache = schema
            return schema
        finally:
            conn.close()

    def get_table_preview(self, table_name: str, limit: int = 50, offset: int = 0) -> dict[str, Any]:
        schema = self.get_schema()
        if table_name not in schema.tables:
            raise ValueError(f"Unknown table '{table_name}'.")
        safe_tname = table_name.replace('"', '""')
        conn = self._open_readonly(self.active_db_path)  # type: ignore[arg-type]
        try:
            cur = conn.execute(
                f'SELECT * FROM "{safe_tname}" LIMIT ? OFFSET ?',
                (limit, offset),
            )
            columns = [desc[0] for desc in cur.description] if cur.description else []
            rows = [dict(r) for r in cur.fetchall()]
            return {
                "table": table_name,
                "columns": columns,
                "rows": rows,
                "total_rows": schema.tables[table_name].row_count,
                "limit": limit,
                "offset": offset,
            }
        finally:
            conn.close()

    def execute_readonly(
        self,
        sql: str,
        params: list[Any] | tuple[Any, ...] = (),
        timeout_seconds: float = QUERY_TIMEOUT_SECONDS,
    ) -> dict[str, Any]:
        if not self.is_connected or not self.active_db_path:
            raise RuntimeError("No active database connection.")

        conn = self._open_readonly(self.active_db_path)
        start = time.perf_counter()

        def progress_callback() -> int:
            if (time.perf_counter() - start) > timeout_seconds:
                return 1
            return 0

        conn.set_progress_handler(progress_callback, 10000)
        try:
            cur = conn.execute(sql, tuple(params))
            columns = [desc[0] for desc in cur.description] if cur.description else []
            fetched = cur.fetchall()
            duration_ms = (time.perf_counter() - start) * 1000.0
            rows = [dict(r) for r in fetched]
            return {
                "columns": columns,
                "rows": rows,
                "row_count": len(rows),
                "execution_time_ms": round(duration_ms, 3),
            }
        finally:
            conn.set_progress_handler(None, 0)
            conn.close()

    def explain_query_plan(
        self,
        sql: str,
        params: list[Any] | tuple[Any, ...] = (),
    ) -> dict[str, Any]:
        if not self.is_connected or not self.active_db_path:
            raise RuntimeError("No active database connection.")
        clean_sql = sql.strip().rstrip(";")
        conn = self._open_readonly(self.active_db_path)
        try:
            rows = conn.execute(f"EXPLAIN QUERY PLAN {clean_sql}", tuple(params)).fetchall()
            plan_steps = [
                {
                    "id": r["id"],
                    "parent": r["parent"],
                    "notused": r["notused"],
                    "detail": r["detail"],
                }
                for r in rows
            ]
            advisories = _build_plan_advisories(plan_steps)
            return {"plan": plan_steps, "advisories": advisories}
        finally:
            conn.close()


def _build_plan_advisories(plan_steps: list[dict[str, Any]]) -> list[dict[str, str]]:
    """Produce deterministic optimization observations strictly from actual SQLite EQP rows."""
    advisories: list[dict[str, str]] = []
    if not plan_steps:
        return advisories

    details = [step["detail"] for step in plan_steps]
    has_scan = any("SCAN " in d and "USING COVERING INDEX" not in d for d in details)
    has_search = any("SEARCH " in d for d in details)
    has_temp_btree = any("USE TEMP B-TREE" in d for d in details)
    has_index = any("USING INDEX" in d or "USING COVERING INDEX" in d or "USING INTEGER PRIMARY KEY" in d for d in details)

    for d in details:
        if "SCAN " in d and "USING COVERING INDEX" not in d:
            advisories.append(
                {
                    "severity": "info",
                    "title": "Full Table Scan Detected",
                    "detail": f"Plan step '{d}' performs a sequential table scan. Adding a selective WHERE filter or index on filtered columns can reduce rows scanned.",
                }
            )
        if "USE TEMP B-TREE FOR ORDER BY" in d:
            advisories.append(
                {
                    "severity": "warning",
                    "title": "Temporary B-Tree Sort",
                    "detail": f"Plan step '{d}' allocates a temporary B-tree to sort results because no matching index order exists.",
                }
            )
        elif "USE TEMP B-TREE FOR GROUP BY" in d:
            advisories.append(
                {
                    "severity": "warning",
                    "title": "Temporary B-Tree Grouping",
                    "detail": f"Plan step '{d}' builds a temporary B-tree for grouping.",
                }
            )
        if "USING INDEX" in d or "USING COVERING INDEX" in d or "USING INTEGER PRIMARY KEY" in d:
            advisories.append(
                {
                    "severity": "good",
                    "title": "Index Utilization Confirmed",
                    "detail": f"Plan step '{d}' leverages an index or primary key lookup.",
                }
            )

    if has_search and not has_scan and not has_temp_btree:
        advisories.append(
            {
                "severity": "good",
                "title": "Optimal Indexed Access Path",
                "detail": "All table accesses in this plan use indexed searches without temporary sorting B-trees.",
            }
        )
    elif not advisories and has_index:
        advisories.append(
            {
                "severity": "good",
                "title": "Index Access",
                "detail": "Query plan uses index metadata.",
            }
        )
    return advisories
