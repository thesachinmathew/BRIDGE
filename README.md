# BRIDGE — Natural Language Driven Framework for Intelligent Data Retrieval and Database Query Analysis

BRIDGE is a locally executable web application that translates everyday English questions into validated, executable SQLite queries using a **Rule-Based Natural Language Processing and Deterministic SQL Generation Engine**.

No LLMs, Ollama, cloud APIs, or external inference services are used anywhere in the system.

## Architecture

- **Frontend**: React, TypeScript, Vite, Tailwind CSS, Framer Motion, Lucide React, Recharts, React Router, TanStack Table, Prism Syntax Highlighting.
- **Backend**: Python, FastAPI, Pydantic, SQLite (`sqlite3`), SQLGlot (AST validation), pandas, RapidFuzz (fuzzy typo tolerance).
- **Local Databases**:
  - `data/sample_database.db`: Deterministic synthetic academic database (`departments`, `courses`, `students`, `enrollments`, `marks`, `attendance`).
  - `data/vocabulary.db`: Local SQLite vocabulary and synonym repository (270+ initial terms and multiword phrase patterns).
  - `data/bridge_app.db`: Local persistence for query history, saved queries, application settings, and evaluation runs.

## Quick Start

### Prerequisites

- Python 3.11+
- Node.js 20+ and npm

### 1. Install Dependencies

```bash
pip install -r requirements.txt
cd frontend
npm install
cd ..
```

### 2. Initialize Databases

```bash
python scripts/initialize.py
```

### 3. Launch BRIDGE

- **Windows**: Double-click `start.bat` or run `.\start.bat`
- **Linux / macOS**: `chmod +x start.sh && ./start.sh`

Manual launch (two terminals):

```bash
# Terminal 1 (Backend)
cd backend
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000

# Terminal 2 (Frontend)
cd frontend
npm run dev
```

Open `http://localhost:5173` in your browser. Backend OpenAPI docs are available at `http://127.0.0.1:8000/docs`.

## Running Tests

```bash
python -m pytest backend/tests/test_bridge.py -v
```
