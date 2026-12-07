@echo off
setlocal
cd /d "%~dp0"

echo ============================================================
echo   BRIDGE - Local Natural Language to SQL Query Platform
echo ============================================================

echo [1/3] Initializing sample database and local vocabulary...
python scripts\initialize.py
if errorlevel 1 (
    echo Initialization failed. Ensure Python 3.11+ and requirements.txt are installed.
    exit /b 1
)

echo [2/3] Starting FastAPI backend on http://127.0.0.1:8000 ...
start "BRIDGE Backend" cmd /k "cd /d %~dp0backend && python -m uvicorn app.main:app --host 127.0.0.1 --port 8000"

echo [3/3] Starting Vite frontend on http://localhost:5173 ...
start "BRIDGE Frontend" cmd /k "cd /d %~dp0frontend && npm run dev"

timeout /t 3 /nobreak >nul
start "" "http://localhost:5173"

echo BRIDGE is launching! Close the spawned terminal windows to stop the servers.
