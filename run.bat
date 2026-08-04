@echo off
REM Cortex - Python (FastAPI) development runner
cd /d %~dp0

if not exist .venv (
  echo Creating virtual environment...
  python -m venv .venv
)

echo Installing dependencies...
.venv\Scripts\python -m pip install -r requirements.txt
if errorlevel 1 goto :error

echo.
echo Starting Cortex at http://localhost:3000
.venv\Scripts\python -m uvicorn app:app --reload --port 3000
goto :eof

:error
echo.
echo Failed to install dependencies. Check your Python setup.
exit /b 1
