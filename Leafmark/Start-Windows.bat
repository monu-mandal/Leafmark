@echo off
setlocal
cd /d "%~dp0"
docker info >nul 2>&1
if errorlevel 1 (
  echo Docker Desktop is not running. Start Docker Desktop and try again.
  pause
  exit /b 1
)
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\setup-env.ps1"
if errorlevel 1 exit /b 1
echo Building Leafmark. First run downloads the MiniLM model and container images.
docker compose up -d --build
if errorlevel 1 (
  echo Start failed. Run docker compose logs api to inspect the backend.
  pause
  exit /b 1
)
docker compose ps
echo Leafmark: http://127.0.0.1:3000
start "" http://127.0.0.1:3000
pause
