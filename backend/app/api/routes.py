"""FastAPI REST API routes for BRIDGE."""

from __future__ import annotations

import time
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile

from app.core.config import ADMIN_TOKEN, DEMO_READONLY, ENGINE_NAME, ENGINE_VERSION, IS_VERCEL
from app.nlp.normalizer import normalize_text
from app.nlp.phrase_matcher import match_vocabulary
from app.nlp.tokenizer import tokenize
from app.schemas.api_models import (
    DatabaseConnectRequest,
    EvaluationRunRequest,
    NaturalLanguageRequest,
    SQLRequest,
    SavedQueryCreate,
    SavedQueryUpdate,
    SettingsUpdateRequest,
    VocabularyEntryCreate,
    VocabularyEntryUpdate,
    VocabularyImportRequest,
    VocabularyTestRequest,
)
from app.security.auth import require_admin_access
from app.services.container import container

router = APIRouter(prefix="/api")


def _get_runtime_thresholds() -> tuple[int, float, float, float]:
    s = container.app_store.get_settings()
    default_limit = int(s.get("default_limit", "100"))
    conf_thresh = float(s.get("confidence_threshold", "0.48"))
    fuzzy_thresh = float(s.get("fuzzy_threshold", "82"))
    timeout_sec = float(s.get("query_timeout_ms", "5000")) / 1000.0
    return default_limit, conf_thresh, fuzzy_thresh, timeout_sec


def _generate_schema_suggestions(schema: Any) -> list[dict[str, str]]:
    """Dynamically build suggested natural-language queries from the active schema."""
    if not schema or not schema.tables:
        return []
    tables = list(schema.tables.keys())
    suggestions: list[dict[str, str]] = []
    if {"students", "departments", "marks"}.issubset(set(tables)):
        return [
            {"label": "Basic retrieval", "query": "Retrieve student data"},
            {"label": "Synonym mapping", "query": "Show all learners"},
            {"label": "Join & filter", "query": "Find students who scored more than 80 marks"},
            {"label": "Group & count", "query": "Count students in each department"},
            {"label": "Top ranking", "query": "Show the top five departments with the highest average student marks"},
            {"label": "Left join null", "query": "Show students who have no enrollments"},
            {"label": "Distinct projection", "query": "Show all unique cities"},
            {"label": "Attendance threshold", "query": "Find students with attendance below 75"},
        ]
    for tname, tschema in list(schema.tables.items())[:4]:
        suggestions.append({"label": f"Inspect {tname}", "query": f"Retrieve {tname} data"})
        suggestions.append({"label": f"Count {tname}", "query": f"Count total {tname}"})
        for col in tschema.columns:
            if any(k in col.data_type for k in ("INT", "REAL", "NUM")) and not col.is_primary_key and not col.is_foreign_key:
                suggestions.append({"label": f"Average {col.name}", "query": f"Calculate average {col.name} in {tname}"})
                break
    return suggestions[:8]


@router.get("/health")
def health_check() -> dict[str, Any]:
    return {
        "status": "healthy",
        "engine": ENGINE_NAME,
        "version": ENGINE_VERSION,
        "database_connected": container.db_manager.is_connected,
        "active_database": container.db_manager.active_database_name,
    }


@router.get("/system/status")
def system_status() -> dict[str, Any]:
    vocab_stats = container.vocab_repo.get_stats()
    query_stats = container.app_store.get_query_stats()
    connected = container.db_manager.is_connected
    schema = container.db_manager.get_schema() if connected else None
    raw_settings = container.app_store.get_settings()
    safe_settings = {k: v for k, v in raw_settings.items() if k != "active_db_path"}

    return {
        "backend_status": "online",
        "nlp_engine_status": "ready",
        "nlp_engine_name": ENGINE_NAME,
        "nlp_engine_version": ENGINE_VERSION,
        "database_connected": connected,
        "active_database": schema.database_name if schema else None,
        "table_count": len(schema.tables) if schema else 0,
        "total_records": schema.total_records if schema else 0,
        "relationship_count": len(schema.relationships) if schema else 0,
        "vocabulary_status": "ready" if vocab_stats["total_entries"] > 0 else "empty",
        "vocabulary_count": vocab_stats["total_entries"],
        "vocabulary_stats": vocab_stats,
        "query_stats": query_stats,
        "supported_operations": [
            "SELECT", "DISTINCT", "COUNT", "SUM", "AVG", "MIN", "MAX",
            "WHERE", "AND/OR", "BETWEEN", "LIKE", "IS NULL", "IS NOT NULL",
            "INNER JOIN", "LEFT JOIN", "GROUP BY", "HAVING", "ORDER BY", "LIMIT",
        ],
        "suggested_queries": _generate_schema_suggestions(schema),
        "settings": safe_settings,
        "deployment": {
            "is_vercel": IS_VERCEL,
            "demo_readonly": DEMO_READONLY,
            "admin_auth_required": bool(ADMIN_TOKEN),
            "runtime_storage": "ephemeral_tmp" if IS_VERCEL else "local_disk",
        },
    }


# ---------------- DATABASE ENDPOINTS ----------------

@router.get("/database")
def get_database_info() -> dict[str, Any]:
    connected = container.db_manager.is_connected
    schema = container.db_manager.get_schema() if connected else None
    return {
        "connected": connected,
        "active_database": schema.database_name if schema else None,
        "table_count": len(schema.tables) if schema else 0,
        "total_records": schema.total_records if schema else 0,
        "available_databases": container.db_manager.list_available_databases(),
    }


@router.get("/database/tables")
def get_database_tables() -> dict[str, Any]:
    if not container.db_manager.is_connected:
        raise HTTPException(status_code=400, detail="No active database connection.")
    schema = container.db_manager.get_schema()
    return {"database": schema.database_name, "tables": schema.to_dict()["tables"]}


@router.get("/database/tables/{table_name}/records")
def get_table_records(
    table_name: str,
    limit: int = Query(default=50, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
) -> dict[str, Any]:
    if not container.db_manager.is_connected:
        raise HTTPException(status_code=400, detail="No active database connection.")
    try:
        return container.db_manager.get_table_preview(table_name, limit=limit, offset=offset)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/database/connect", dependencies=[Depends(require_admin_access)])
def connect_database(req: DatabaseConnectRequest) -> dict[str, Any]:
    try:
        target = container.db_manager.resolve_database_identifier(req.path)
        schema = container.db_manager.connect(target)
        container.app_store.update_settings(
            {"active_db_path": schema.database_path, "active_db_name": schema.database_name}
        )
        return {"connected": True, "schema": schema.to_dict()}
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/database/upload", dependencies=[Depends(require_admin_access)])
async def upload_database(file: UploadFile = File(...)) -> dict[str, Any]:
    if not file.filename:
        raise HTTPException(status_code=400, detail="Uploaded file must have a filename.")
    raw = await file.read()
    try:
        saved_path = container.db_manager.save_uploaded_database(file.filename, raw)
        schema = container.db_manager.connect(saved_path)
        container.app_store.update_settings(
            {"active_db_path": schema.database_path, "active_db_name": schema.database_name}
        )
        return {"uploaded": True, "connected": True, "schema": schema.to_dict()}
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Invalid SQLite file: {exc}") from exc


@router.post("/database/disconnect", dependencies=[Depends(require_admin_access)])
def disconnect_database() -> dict[str, Any]:
    container.db_manager.disconnect()
    return {"connected": False, "active_database": None}


# ---------------- SCHEMA ENDPOINTS ----------------

@router.get("/schema")
def get_schema() -> dict[str, Any]:
    if not container.db_manager.is_connected:
        raise HTTPException(status_code=400, detail="No active database connection.")
    return container.db_manager.get_schema().to_dict()


@router.get("/schema/tables")
def get_schema_tables() -> dict[str, Any]:
    if not container.db_manager.is_connected:
        raise HTTPException(status_code=400, detail="No active database connection.")
    schema = container.db_manager.get_schema().to_dict()
    return {"database_name": schema["database_name"], "tables": schema["tables"]}


@router.get("/schema/relationships")
def get_schema_relationships() -> dict[str, Any]:
    if not container.db_manager.is_connected:
        raise HTTPException(status_code=400, detail="No active database connection.")
    schema = container.db_manager.get_schema().to_dict()
    return {"database_name": schema["database_name"], "relationships": schema["relationships"]}


# ---------------- NLP ENDPOINTS ----------------

@router.post("/nlp/tokenize")
def nlp_tokenize(req: NaturalLanguageRequest) -> dict[str, Any]:
    norm = normalize_text(req.query)
    toks = tokenize(norm)
    return {
        "original": norm.original,
        "normalized": norm.normalized,
        "spelling_corrections": norm.spelling_corrections,
        "dates_found": norm.dates_found,
        "quoted_literals": norm.quoted_literals,
        "tokens": [t.to_dict() for t in toks],
    }


@router.post("/nlp/match")
def nlp_match(req: NaturalLanguageRequest) -> dict[str, Any]:
    _, _, fuzzy_thresh, _ = _get_runtime_thresholds()
    norm = normalize_text(req.query)
    toks = tokenize(norm)
    res = match_vocabulary(toks, container.nlp_processor.resolver, fuzzy_threshold=fuzzy_thresh)
    return {
        "normalized": norm.normalized,
        "tokens": [t.to_dict() for t in toks],
        "matches": [m.to_dict() for m in res.matches],
        "unrecognized_tokens": [t.to_dict() for t in res.unrecognized_tokens],
    }


@router.post("/nlp/interpret")
@router.post("/nlp/process")
def nlp_process(req: NaturalLanguageRequest) -> dict[str, Any]:
    if not container.db_manager.is_connected:
        raise HTTPException(status_code=400, detail="No active database connection. Connect to a database first.")
    default_limit, conf_thresh, fuzzy_thresh, _ = _get_runtime_thresholds()
    schema = container.db_manager.get_schema()
    res = container.nlp_processor.process(
        req.query,
        schema=schema,
        fuzzy_threshold=fuzzy_thresh,
        confidence_threshold=conf_thresh,
        default_limit=req.limit or default_limit,
    )
    payload = res.to_dict()
    if res.generated_sql:
        val_t0 = time.perf_counter()
        val_res = container.validator.validate(res.generated_sql, schema=schema, default_limit=req.limit or default_limit)
        payload["validation"] = val_res.to_dict()
        payload["timings"]["validation_ms"] = round((time.perf_counter() - val_t0) * 1000.0, 3)
    else:
        payload["validation"] = {
            "valid": False,
            "sanitized_sql": "",
            "statement_type": "NONE",
            "errors": [res.explanation],
            "warnings": [],
            "referenced_tables": [],
            "referenced_columns": [],
            "limit_applied": None,
        }
        payload["timings"]["validation_ms"] = 0.0
    return payload


# ---------------- VOCABULARY ENDPOINTS ----------------

@router.get("/vocabulary")
def list_vocabulary(search: str | None = None, category: str | None = None) -> dict[str, Any]:
    entries = container.vocab_repo.list_entries(search=search, category=category)
    stats = container.vocab_repo.get_stats()
    return {"entries": entries, "stats": stats}


@router.post("/vocabulary", dependencies=[Depends(require_admin_access)])
def create_vocabulary_entry(req: VocabularyEntryCreate) -> dict[str, Any]:
    try:
        entry = container.vocab_repo.create_entry(req.model_dump())
        total = container.nlp_processor.reload_vocabulary()
        return {"entry": entry, "total_entries": total}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.put("/vocabulary/{entry_id}", dependencies=[Depends(require_admin_access)])
def update_vocabulary_entry(entry_id: int, req: VocabularyEntryUpdate) -> dict[str, Any]:
    payload = {k: v for k, v in req.model_dump().items() if v is not None}
    try:
        updated = container.vocab_repo.update_entry(entry_id, payload)
        if not updated:
            raise HTTPException(status_code=404, detail="Vocabulary entry not found.")
        total = container.nlp_processor.reload_vocabulary()
        return {"entry": updated, "total_entries": total}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.delete("/vocabulary/{entry_id}", dependencies=[Depends(require_admin_access)])
def delete_vocabulary_entry(entry_id: int) -> dict[str, Any]:
    deleted = container.vocab_repo.delete_entry(entry_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Vocabulary entry not found.")
    total = container.nlp_processor.reload_vocabulary()
    return {"deleted": True, "total_entries": total}


@router.post("/vocabulary/test")
def test_vocabulary_sentence(req: VocabularyTestRequest) -> dict[str, Any]:
    _, _, fuzzy_thresh, _ = _get_runtime_thresholds()
    norm = normalize_text(req.sentence)
    toks = tokenize(norm)
    res = match_vocabulary(toks, container.nlp_processor.resolver, fuzzy_threshold=fuzzy_thresh)

    schema_matches: list[dict[str, Any]] = []
    if container.db_manager.is_connected:
        from app.nlp.entity_extractor import extract_entities
        schema = container.db_manager.get_schema()
        ents = extract_entities(toks, res.matches, schema, fuzzy_threshold=fuzzy_thresh)
        schema_matches = (
            [e.to_dict() for e in ents.table_mentions]
            + [e.to_dict() for e in ents.column_mentions]
            + [e.to_dict() for e in ents.value_mentions]
        )

    matched_schema_token_indices = {
        idx
        for e in schema_matches
        for idx in range(e["token_index"], e["end_token_index"] + 1)
    }
    unrecognized = [
        t.text for t in res.unrecognized_tokens if t.index not in matched_schema_token_indices
    ]

    return {
        "original": req.sentence,
        "normalized": norm.normalized,
        "recognized_words": [m.to_dict() for m in res.matches if m.match_type != "phrase"],
        "recognized_phrases": [m.to_dict() for m in res.matches if m.match_type == "phrase"],
        "all_matches": [m.to_dict() for m in res.matches],
        "canonical_operations": list(dict.fromkeys(m.canonical_operation for m in res.matches)),
        "unrecognized_words": unrecognized,
        "schema_matches": schema_matches,
    }


@router.post("/vocabulary/import", dependencies=[Depends(require_admin_access)])
def import_vocabulary(req: VocabularyImportRequest) -> dict[str, Any]:
    summary = container.vocab_repo.bulk_import(req.entries, overwrite=req.overwrite)
    total = container.nlp_processor.reload_vocabulary()
    return {**summary, "total_entries": total}


@router.get("/vocabulary/export")
def export_vocabulary() -> dict[str, Any]:
    entries = container.vocab_repo.export_all()
    return {"count": len(entries), "entries": entries}


# ---------------- QUERY GENERATION, VALIDATION, EXECUTION & ANALYSIS ----------------

@router.post("/query/generate")
def generate_query(req: NaturalLanguageRequest) -> dict[str, Any]:
    return nlp_process(req)


@router.post("/query/validate")
def validate_query(req: SQLRequest) -> dict[str, Any]:
    default_limit, _, _, _ = _get_runtime_thresholds()
    schema = container.db_manager.get_schema() if container.db_manager.is_connected else None
    val = container.validator.validate(req.sql, schema=schema, default_limit=default_limit)
    return val.to_dict()


@router.post("/query/execute")
def execute_query(req: SQLRequest) -> dict[str, Any]:
    if not container.db_manager.is_connected:
        raise HTTPException(status_code=400, detail="No active database connection.")
    default_limit, _, _, timeout_sec = _get_runtime_thresholds()
    schema = container.db_manager.get_schema()

    val_t0 = time.perf_counter()
    val = container.validator.validate(req.sql, schema=schema, default_limit=default_limit)
    val_ms = round((time.perf_counter() - val_t0) * 1000.0, 3)

    if not val.valid:
        if req.record_history:
            container.app_store.add_history(
                {
                    "original_input": req.natural_language or req.sql,
                    "generated_sql": req.sql,
                    "validation_status": "rejected",
                    "execution_status": "rejected",
                    "error_message": "; ".join(val.errors),
                    "database_name": schema.database_name,
                    "timings": {"validation_ms": val_ms},
                }
            )
        raise HTTPException(status_code=400, detail={"message": "SQL validation failed", "errors": val.errors, "validation": val.to_dict()})

    exec_sql = req.sql if req.params else val.sanitized_sql
    try:
        exec_res = container.db_manager.execute_readonly(
            exec_sql,
            params=req.params,
            timeout_seconds=timeout_sec,
        )
        eqp = container.db_manager.explain_query_plan(exec_sql, params=req.params)
    except Exception as exc:
        if req.record_history:
            container.app_store.add_history(
                {
                    "original_input": req.natural_language or val.sanitized_sql,
                    "generated_sql": val.sanitized_sql,
                    "validation_status": "valid",
                    "execution_status": "error",
                    "error_message": str(exc),
                    "database_name": schema.database_name,
                    "timings": {"validation_ms": val_ms},
                }
            )
        raise HTTPException(status_code=400, detail=f"Query execution error: {exc}") from exc

    return {
        "validation": val.to_dict(),
        "validation_time_ms": val_ms,
        "columns": exec_res["columns"],
        "rows": exec_res["rows"],
        "row_count": exec_res["row_count"],
        "execution_time_ms": exec_res["execution_time_ms"],
        "query_plan": eqp["plan"],
        "advisories": eqp["advisories"],
    }


@router.post("/query/run-nl")
def run_natural_language_pipeline(req: NaturalLanguageRequest) -> dict[str, Any]:
    """Full end-to-end execution: NL -> NLP -> Validate -> Execute -> Explain Plan -> Persist History."""
    if not container.db_manager.is_connected:
        raise HTTPException(status_code=400, detail="No active database connection.")

    default_limit, conf_thresh, fuzzy_thresh, timeout_sec = _get_runtime_thresholds()
    schema = container.db_manager.get_schema()

    nlp_res = container.nlp_processor.process(
        req.query,
        schema=schema,
        fuzzy_threshold=fuzzy_thresh,
        confidence_threshold=conf_thresh,
        default_limit=req.limit or default_limit,
    )
    payload = nlp_res.to_dict()

    if nlp_res.status != "ready" or not nlp_res.generated_sql:
        exec_status = "rejected" if nlp_res.status == "rejected" else "clarification_required"
        container.app_store.add_history(
            {
                "original_input": req.query,
                "tokenized_sentence": nlp_res.tokens,
                "matched_vocabulary": nlp_res.matched_vocabulary,
                "structured_interpretation": nlp_res.structured_query or {},
                "generated_sql": nlp_res.generated_sql,
                "validation_status": "not_validated",
                "execution_status": exec_status,
                "nlp_duration_ms": nlp_res.timings["total_nlp_ms"],
                "confidence_score": nlp_res.confidence.overall_score,
                "error_message": nlp_res.explanation,
                "database_name": schema.database_name,
                "timings": nlp_res.timings,
            }
        )
        payload["validation"] = None
        payload["execution"] = None
        payload["query_plan"] = []
        payload["advisories"] = []
        return payload

    val_t0 = time.perf_counter()
    val = container.validator.validate(nlp_res.generated_sql, schema=schema, default_limit=req.limit or default_limit)
    val_ms = round((time.perf_counter() - val_t0) * 1000.0, 3)
    payload["validation"] = val.to_dict()
    payload["timings"]["validation_ms"] = val_ms

    if not val.valid:
        container.app_store.add_history(
            {
                "original_input": req.query,
                "tokenized_sentence": nlp_res.tokens,
                "matched_vocabulary": nlp_res.matched_vocabulary,
                "structured_interpretation": nlp_res.structured_query or {},
                "generated_sql": nlp_res.generated_sql,
                "validation_status": "rejected",
                "execution_status": "rejected",
                "nlp_duration_ms": nlp_res.timings["total_nlp_ms"],
                "confidence_score": nlp_res.confidence.overall_score,
                "error_message": "; ".join(val.errors),
                "database_name": schema.database_name,
                "timings": payload["timings"],
            }
        )
        payload["execution"] = None
        payload["query_plan"] = []
        payload["advisories"] = []
        return payload

    exec_sql = nlp_res.parameterized_sql if nlp_res.parameterized_sql else val.sanitized_sql
    exec_params = nlp_res.params if nlp_res.parameterized_sql else []
    try:
        exec_res = container.db_manager.execute_readonly(exec_sql, params=exec_params, timeout_seconds=timeout_sec)
        eqp = container.db_manager.explain_query_plan(exec_sql, params=exec_params)
        payload["timings"]["db_execution_ms"] = exec_res["execution_time_ms"]
        payload["timings"]["total_request_ms"] = round(
            nlp_res.timings["total_nlp_ms"] + val_ms + exec_res["execution_time_ms"], 3
        )
        payload["execution"] = exec_res
        payload["query_plan"] = eqp["plan"]
        payload["advisories"] = eqp["advisories"]

        container.app_store.add_history(
            {
                "original_input": req.query,
                "tokenized_sentence": nlp_res.tokens,
                "matched_vocabulary": nlp_res.matched_vocabulary,
                "structured_interpretation": nlp_res.structured_query or {},
                "generated_sql": val.sanitized_sql,
                "validation_status": "valid",
                "execution_status": "success",
                "execution_duration_ms": exec_res["execution_time_ms"],
                "nlp_duration_ms": nlp_res.timings["total_nlp_ms"],
                "row_count": exec_res["row_count"],
                "confidence_score": nlp_res.confidence.overall_score,
                "database_name": schema.database_name,
                "timings": payload["timings"],
            }
        )
    except Exception as exc:
        payload["execution"] = {"error": str(exc), "columns": [], "rows": [], "row_count": 0, "execution_time_ms": 0.0}
        payload["query_plan"] = []
        payload["advisories"] = []
        container.app_store.add_history(
            {
                "original_input": req.query,
                "tokenized_sentence": nlp_res.tokens,
                "matched_vocabulary": nlp_res.matched_vocabulary,
                "structured_interpretation": nlp_res.structured_query or {},
                "generated_sql": val.sanitized_sql,
                "validation_status": "valid",
                "execution_status": "error",
                "nlp_duration_ms": nlp_res.timings["total_nlp_ms"],
                "confidence_score": nlp_res.confidence.overall_score,
                "error_message": str(exc),
                "database_name": schema.database_name,
                "timings": payload["timings"],
            }
        )

    return payload


@router.post("/query/analyse")
def analyse_query(req: SQLRequest) -> dict[str, Any]:
    if not container.db_manager.is_connected:
        raise HTTPException(status_code=400, detail="No active database connection.")
    default_limit, _, _, _ = _get_runtime_thresholds()
    schema = container.db_manager.get_schema()
    val = container.validator.validate(req.sql, schema=schema, default_limit=default_limit)
    if not val.valid:
        raise HTTPException(status_code=400, detail={"message": "SQL validation failed", "errors": val.errors})
    eqp = container.db_manager.explain_query_plan(val.sanitized_sql)
    return {
        "sql": val.sanitized_sql,
        "validation": val.to_dict(),
        "query_plan": eqp["plan"],
        "advisories": eqp["advisories"],
    }


# ---------------- HISTORY, SAVED QUERIES, SETTINGS, PERFORMANCE, EVALUATION ----------------

@router.get("/query/history")
def get_query_history(limit: int = 200, search: str | None = None, status: str | None = None) -> dict[str, Any]:
    items = container.app_store.list_history(limit=limit, search=search, status=status)
    return {"history": items, "stats": container.app_store.get_query_stats()}


@router.delete("/query/history", dependencies=[Depends(require_admin_access)])
def clear_query_history() -> dict[str, Any]:
    removed = container.app_store.clear_history()
    return {"cleared": removed}


@router.get("/query/saved")
def get_saved_queries() -> dict[str, Any]:
    return {"saved_queries": container.app_store.list_saved_queries()}


@router.post("/query/saved", dependencies=[Depends(require_admin_access)])
def create_saved_query(req: SavedQueryCreate) -> dict[str, Any]:
    db_name = container.db_manager.active_database_name or "sample_database.db"
    created = container.app_store.create_saved_query({**req.model_dump(), "database_name": db_name})
    return {"saved_query": created}


@router.put("/query/saved/{query_id}", dependencies=[Depends(require_admin_access)])
def update_saved_query(query_id: int, req: SavedQueryUpdate) -> dict[str, Any]:
    payload = {k: v for k, v in req.model_dump().items() if v is not None}
    updated = container.app_store.update_saved_query(query_id, payload)
    if not updated:
        raise HTTPException(status_code=404, detail="Saved query not found.")
    return {"saved_query": updated}


@router.delete("/query/saved/{query_id}", dependencies=[Depends(require_admin_access)])
def delete_saved_query(query_id: int) -> dict[str, Any]:
    deleted = container.app_store.delete_saved_query(query_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Saved query not found.")
    return {"deleted": True}


@router.get("/settings")
def get_settings() -> dict[str, Any]:
    raw_settings = container.app_store.get_settings()
    safe_settings = {k: v for k, v in raw_settings.items() if k != "active_db_path"}
    return {"settings": safe_settings}


@router.put("/settings", dependencies=[Depends(require_admin_access)])
def update_settings(req: SettingsUpdateRequest) -> dict[str, Any]:
    updates = {k: v for k, v in req.model_dump().items() if v is not None}
    updated = container.app_store.update_settings(updates)
    safe_settings = {k: v for k, v in updated.items() if k != "active_db_path"}
    return {"settings": safe_settings}


@router.get("/performance")
def get_performance_metrics() -> dict[str, Any]:
    history = container.app_store.list_history(limit=100)
    stats = container.app_store.get_query_stats()
    stage_totals: dict[str, list[float]] = {
        "preprocessing_ms": [],
        "vocabulary_matching_ms": [],
        "intent_extraction_ms": [],
        "schema_linking_ms": [],
        "sql_generation_ms": [],
        "validation_ms": [],
        "db_execution_ms": [],
        "total_request_ms": [],
    }
    series: list[dict[str, Any]] = []
    for item in reversed(history):
        t = item.get("timings") or {}
        for k in stage_totals:
            if k in t and isinstance(t[k], (int, float)):
                stage_totals[k].append(float(t[k]))
        series.append(
            {
                "id": item["id"],
                "query": item["original_input"][:36],
                "nlp_ms": round(item.get("nlp_duration_ms", 0.0), 3),
                "execution_ms": round(item.get("execution_duration_ms", 0.0), 3),
                "total_ms": round(t.get("total_request_ms", item.get("nlp_duration_ms", 0.0) + item.get("execution_duration_ms", 0.0)), 3),
                "status": item["execution_status"],
                "rows": item["row_count"],
                "created_at": item["created_at"],
            }
        )

    stage_averages = {
        k: round(sum(v) / len(v), 3) if v else 0.0 for k, v in stage_totals.items()
    }
    return {
        "summary": stats,
        "stage_averages": stage_averages,
        "recent_measurements": series[-30:],
    }


@router.get("/evaluation")
def get_evaluation_state() -> dict[str, Any]:
    cases = container.evaluation_service.load_cases()
    latest = container.app_store.get_latest_evaluation_run()
    return {
        "cases": cases,
        "total_cases": len(cases),
        "latest_run": latest,
        "evaluated": latest is not None,
    }


@router.post("/evaluation/run")
def run_evaluation(req: EvaluationRunRequest | None = None) -> dict[str, Any]:
    if not container.db_manager.is_connected:
        raise HTTPException(status_code=400, detail="Connect to a database before running evaluation tests.")
    test_ids = req.test_ids if req else None
    run = container.evaluation_service.run_suite(test_ids=test_ids)
    return {"evaluated": True, "run": run}
