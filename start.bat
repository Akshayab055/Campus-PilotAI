@echo off
setlocal
cd /d "%~dp0"
if not exist "backend\.venv\Scripts\python.exe" (
  echo Create the backend virtual environment and install the requirements first.
  exit /b 1
)
if not exist "frontend\node_modules\.bin\vite.cmd" (
  echo Run npm.cmd ci in the frontend folder first.
  exit /b 1
)
start "CampusPilot Backend" /D "%~dp0backend" cmd /k ".venv\Scripts\python.exe -m uvicorn app.main:app --host localhost --port 8000 --no-access-log"
start "CampusPilot Frontend" /D "%~dp0frontend" cmd /k "npm.cmd run dev -- --host localhost --strictPort"
echo Open http://localhost:5173
