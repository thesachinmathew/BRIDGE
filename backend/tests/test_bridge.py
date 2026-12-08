"""Comprehensive backend, NLP, security, Vercel runtime, and API tests for BRIDGE."""

from __future__ import annotations

import json
import os
import subprocess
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

client = TestClient(app)


def test_health_docs_and_no_path_leak() -> None:
    resp = client.get("/api/health")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "healthy"
    assert data["database_connected"] is True

    docs_resp = client.get("/api/docs")
    assert docs_resp.status_code == 200
    openapi_resp = client.get("/api/openapi.json")
    assert openapi_resp.status_code == 200

    status_resp = client.get("/api/system/status")
    assert status_resp.status_code == 200
    status_data = status_resp.json()
    assert status_data["table_count"] == 6
    assert status_data["total_records"] > 1000
    assert status_data["vocabulary_count"] >= 100
    assert "active_database_path" not in status_data
    assert "active_db_path" not in status_data["settings"]

    db_resp = client.get("/api/database")
    assert db_resp.status_code == 200
    db_data = db_resp.json()
    assert "active_database_path" not in db_data
    for item in db_data["available_databases"]:
        assert ":" not in item["path"] or item["path"].startswith("upload:")
        assert "\\" not in item["path"]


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


def test_required_nlp_queries_generate_and_execute() -> None:
    queries = [
        ("Retrieve student data", "FROM students"),
        ("Show all learners", "FROM students"),
        ("Count total students", "COUNT("),
        ("Find students from Chennai", "Chennai"),
        ("Calculate average marks", "AVG("),
        ("Show the top five students by marks", "LIMIT 5"),
        ("Count students in each department", "GROUP BY"),
        ("Find students without enrollments", "LEFT JOIN"),
    ]
    for nl, expected_sql_fragment in queries:
        r = client.post("/api/query/run-nl", json={"query": nl})
        assert r.status_code == 200, f"HTTP failure for '{nl}': {r.text}"
        body = r.json()
        assert body["status"] == "ready", f"Unexpected status for '{nl}': {body}"
        assert expected_sql_fragment in body["generated_sql"], f"SQL mismatch for '{nl}': {body['generated_sql']}"
        assert body["validation"]["valid"] is True
        assert body["execution"]["row_count"] > 0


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


def test_vocabulary_crud_affects_query_processing() -> None:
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


def test_vercel_runtime_seeding_and_demo_protection(tmp_path: Path) -> None:
    """Verify backend/app.main:app boots cleanly from backend/ root under simulated Vercel env."""
    runtime_dir = tmp_path / "bridge-data"
    env = os.environ.copy()
    env["VERCEL"] = "1"
    env["BRIDGE_RUNTIME_DIR"] = str(runtime_dir)
    env.pop("BRIDGE_ADMIN_TOKEN", None)

    script = (
        "from fastapi.testclient import TestClient; "
        "from app.main import app; "
        "c = TestClient(app); "
        "h = c.get('/api/health'); assert h.status_code == 200 and h.json()['database_connected']; "
        "q = c.post('/api/query/run-nl', json={'query': 'Retrieve student data'}); assert q.status_code == 200 and q.json()['execution']['row_count'] > 0; "
        "v = c.post('/api/vocabulary', json={'term': 'x', 'canonical_operation': 'SELECT', 'category': 'Retrieval'}); assert v.status_code == 403; "
        "u = c.post('/api/database/disconnect'); assert u.status_code == 403; "
        "print('VERCEL_SIM_OK')"
    )
    proc = subprocess.run(
        [sys.executable, "-c", script],
        cwd=str(BACKEND_DIR),
        env=env,
        capture_output=True,
        text=True,
        check=True,
    )
    assert "VERCEL_SIM_OK" in proc.stdout
    assert (runtime_dir / "sample_database.db").exists()
    assert (runtime_dir / "vocabulary.db").exists()
    assert (runtime_dir / "bridge_app.db").exists()
    assert (runtime_dir / "evaluation_cases.json").exists()
