@echo off
echo ==========================================
echo  EarthLink Automation Platform - Startup
echo ==========================================
echo.

echo [1/3] Starting Docker services (PostgreSQL + Redis)...
docker compose up -d postgres
if %errorlevel% neq 0 (
    echo ERROR: Could not start PostgreSQL. Is Docker Desktop running?
    pause
    exit /b 1
)
docker compose up -d redis
if %errorlevel% neq 0 (
    echo ERROR: Could not start earthlink_redis on port 6380.
    pause
    exit /b 1
)
echo.

echo [2/3] Starting Backend (FastAPI)...
start "EarthLink Backend" cmd /k "cd backend && pip install -r requirements.txt -q && uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload"
echo.

ping 127.0.0.1 -n 4 > nul

echo [3/3] Starting Frontend (Vite React)...
start "EarthLink Frontend" cmd /k "cd frontend && npm install && npm run dev"
echo.

echo ==========================================
echo  Platform starting...
echo  Backend:  http://localhost:8000
echo  Frontend: http://localhost:5173
echo  API Docs: http://localhost:8000/docs
echo ==========================================
echo.
pause
