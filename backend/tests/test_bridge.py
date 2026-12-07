"""Comprehensive backend, NLP, security, and API tests for BRIDGE."""

from __future__ import annotations

import json
import sys
from pathlib import Path

from fastapi.testclient import TestClient

BACKEND_DIR = Path(__file__).resolve().parents[1]
ROOT_DIR = BACKEND_DIR.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from app.main import app  # noqa: E402
from app.services.container import container  # noqa: E402

client = TestClient(app)


def test_health_and_system_status() -> None:
    resp = client.get("/api/health")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "healthy"
    assert data["database_connected"] is True

    status_resp = client.get("/api/system/status")
    assert status_resp.status_code == 200
    status_data = status_resp.json()
    assert status_data["table_count"] == 6
    assert status_data["total_records"] > 1000
    assert status_data["vocabulary_count"] >= 100


def test_security_validator_rejects_unsafe_sql() -> None:
    unsafe_statements = [
        "INSERT INTO students VALUES (999, 'X', 'x@y.com', 20, 'Male', 'Chennai', 1, '2024-01-01', 'Active');",
        "UPDATE students SET city = 'Delhi';",
        "DELETE FROM students WHERE student_id = 1;",
        "DROP TABLE students;",
        "ALTER TABLE students ADD COLUMN foo TEXT;",
        "CREATE TABLE hack (id INT);",
        "TRUNCATE TABLE students;",
        "ATTACH DATABASE ':memory:' AS mem;",
        "PRAGMA table_info(students);",
        "SELECT * FROM students; DROP TABLE students;",
    ]
    for stmt in unsafe_statements:
        r = client.post("/api/query/validate", json={"sql": stmt})
        assert r.status_code == 200
        assert r.json()["valid"] is False, f"Expected rejection for: {stmt}"

    valid_r = client.post("/api/query/validate", json={"sql": "SELECT * FROM students LIMIT 10;"})
    assert valid_r.status_code == 200
    assert valid_r.json()["valid"] is True


def test_full_evaluation_suite_passes() -> None:
    eval_resp = client.post("/api/evaluation/run", json={})
    assert eval_resp.status_code == 200
    run = eval_resp.json()["run"]
    metrics = run["metrics"]
    results = run["results"]

    failures = [r for r in results if not r["correct"]]
    assert not failures, f"Failed cases: {json.dumps(failures, indent=2)}"
    assert metrics["query_execution_accuracy"] == 100.0
    assert metrics["safety_rejection_rate"] == 100.0
    assert metrics["intent_recognition_accuracy"] == 100.0


def test_end_to_end_run_nl_and_explain_plan() -> None:
    resp = client.post("/api/query/run-nl", json={"query": "Find students who scored more than 80 marks"})
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "ready"
    assert "JOIN marks" in data["generated_sql"]
    assert data["execution"]["row_count"] > 0
    assert len(data["query_plan"]) > 0


def test_vocabulary_crud_affects_query_processing() -> None:
    # Add a custom synonym "scholars" -> students? Let's test a brand new term "undergrads" -> students
    create_resp = client.post(
        "/api/vocabulary",
        json={
            "term": "undergrads",
            "canonical_operation": "ENTITY_ALIAS",
            "category": "Database entities",
            "synonyms": ["undergrad"],
            "priority": 80,
            "target_mapping": "students",
        },
    )
    assert create_resp.status_code == 200
    entry_id = create_resp.json()["entry"]["id"]

    try:
        nlp_resp = client.post("/api/nlp/process", json={"query": "Retrieve all undergrads"})
        assert nlp_resp.status_code == 200
        assert nlp_resp.json()["status"] == "ready"
        assert "FROM students" in nlp_resp.json()["generated_sql"]
    finally:
        del_resp = client.delete(f"/api/vocabulary/{entry_id}")
        assert del_resp.status_code == 200
