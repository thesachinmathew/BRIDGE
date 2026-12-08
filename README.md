# BRIDGE — Natural Language Driven Framework for Intelligent Data Retrieval and Database Query Analysis

BRIDGE is a locally executable and Vercel-deployable web application that translates ordinary English sentences into validated, executable SQLite queries using a **Rule-Based Natural Language Processing and Deterministic SQL Generation Engine**.

No LLMs, Ollama, cloud AI APIs, or external inference services are used anywhere in the system.

## Architecture

- **Frontend (`frontend/`)**: React, TypeScript, Vite, Tailwind CSS, Framer Motion, Lucide React, Recharts, React Router, TanStack Table, Prism Syntax Highlighting.
- **Backend (`backend/`)**: Python, FastAPI (`app.main:app`), Pydantic, SQLite (`sqlite3`), SQLGlot (AST validation), pandas, RapidFuzz (fuzzy typo tolerance).
- **Seed & Runtime Databases**:
  - `backend/data/sample_database.db` (and synced `data/sample_database.db`): Deterministic synthetic academic database (`departments`, `courses`, `students`, `enrollments`, `marks`, `attendance`; 5,138 records).
  - `backend/data/vocabulary.db` (and synced `data/vocabulary.db`): Local SQLite vocabulary and synonym repository (278 initial terms and multiword phrase patterns).
  - `backend/data/evaluation_cases.json` (and synced `data/evaluation_cases.json`): 30 curated evaluation test cases.
  - `bridge_app.db`: Local persistence for query history, saved queries, application settings, and evaluation runs (created in `data/` locally or `/tmp/bridge-data/` on Vercel).

---

## Local Development

### Prerequisites

- Python 3.11+
- Node.js 20+ and npm

### 1. Install Dependencies

```bash
# Backend + test dependencies
pip install -r requirements.txt

# Frontend dependencies
cd frontend
npm install
cd ..
```

### 2. Initialize SQLite Databases

Generates `sample_database.db`, seeds `vocabulary.db`, syncs `evaluation_cases.json` into both `backend/data/` and `data/`, and initializes `data/bridge_app.db`:

```bash
python scripts/initialize.py
```

### 3. Launch BRIDGE Locally

- **Windows**: Double-click `start.bat` or run `.\start.bat`
- **Linux / macOS**: `chmod +x start.sh && ./start.sh`

Manual launch (two terminals):

```bash
# Terminal 1 (Backend on port 8000)
cd backend
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000

# Terminal 2 (Frontend on port 5173 with /api proxy)
cd frontend
npm run dev
```

Open `http://localhost:5173` in your browser. Backend API documentation is available at `http://127.0.0.1:8000/api/docs`.

### 4. Run Tests

```bash
python -m pytest backend/tests/test_bridge.py -v
```

---

## Vercel Multi-Service Deployment

BRIDGE is configured in root `vercel.json` using Vercel's **two-service architecture**:

1. **`frontend` service**
   - Root Directory: `frontend/`
   - Framework Preset: `Vite`
   - Public Route: `/` (plus `frontend/vercel.json` fallback so refreshing nested client routes like `/studio` or `/evaluation` resolves to `/index.html`)
   - API Client: Same-origin `/api` (`frontend/src/services/api.ts`), routed over the shared Vercel domain without hardcoded hostnames.

2. **`backend` service**
   - Root Directory: `backend/`
   - Framework Preset: `FastAPI`
   - Entrypoint: `app.main:app`
   - Public Routes: `/api` and `/api/(.*)` (preserving the `/api` prefix expected by FastAPI)
   - Dependencies: `backend/requirements.txt`
   - API Documentation Routes (non-conflicting with frontend routes):
     - `/api/docs` (Swagger UI)
     - `/api/redoc` (ReDoc)
     - `/api/openapi.json` (OpenAPI schema)

### SQLite Seed Packaging & Temporary Runtime Storage on Vercel

- Vercel builds `backend/` independently, so initial seed assets (`sample_database.db`, `vocabulary.db`, `evaluation_cases.json`) are packaged inside `backend/data/`.
- At runtime on Vercel (`VERCEL=1`), `backend/app/core/config.py` automatically creates `/tmp/bridge-data/` (and `/tmp/bridge-data/uploads/`) and copies the packaged seed assets from `backend/data/` into `/tmp/bridge-data/` on cold start.

### Persistence Limitations on Vercel

SQLite inside Vercel serverless functions is intended for demonstration and evaluation rather than durable multi-instance persistence:

- Runtime database changes (query history, saved queries, evaluation runs, settings) may disappear after a serverless cold start.
- Separate serverless function instances maintain independent `/tmp/bridge-data/` copies.
- Vocabulary modifications and uploaded SQLite files do not persist across cold starts or instances.

### Security & Protected Demonstration Mode

- **SQL Security**: All queries pass SQLGlot AST validation (single-statement read-only `SELECT` only; `INSERT`, `UPDATE`, `DELETE`, `DROP`, `ALTER`, `CREATE`, `TRUNCATE`, `ATTACH`, `DETACH`, and `PRAGMA` are rejected), schema table/column verification, row limits, and read-only SQLite URI connections (`?mode=ro` + `PRAGMA query_only = ON`).
- **Path Privacy**: Raw server filesystem paths are omitted from API responses; database switching accepts safe identifiers (`sample` or `upload:<filename>`).
- **Administrative Endpoint Protection**: On Vercel deployments (`VERCEL=1`), mutating administrative endpoints (database upload/connect/disconnect, vocabulary CRUD/import, saved-query mutations, history clearing, settings updates) default to **Protected Demonstration Mode** (`403 Forbidden`) unless `BRIDGE_ADMIN_TOKEN` is configured in Vercel Environment Variables. When `BRIDGE_ADMIN_TOKEN` is set, supply it in **Settings → Session Admin Token** (`X-Bridge-Admin-Token` / `Authorization: Bearer <token>`).
- **CORS**: Restricted to local Vite development origins, `VERCEL_URL` / `VERCEL_PROJECT_PRODUCTION_URL`, and optional `BRIDGE_ALLOWED_ORIGINS`.
