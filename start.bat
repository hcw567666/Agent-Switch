@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  where py >nul 2>nul
  if errorlevel 1 (
    python -m venv .venv
  ) else (
    py -3 -m venv .venv
  )
  if errorlevel 1 goto fail
)
".venv\Scripts\python.exe" -c "import sys; assert sys.version_info >= (3, 11); import mcp, httpx" >nul 2>nul
if errorlevel 1 (
  ".venv\Scripts\python.exe" -m pip install -r requirements.txt
  if errorlevel 1 goto fail
)
".venv\Scripts\python.exe" dashboard.py
if errorlevel 1 goto fail
exit /b 0
:fail
echo Startup failed. Install Python 3.11+ and check pip network access.
pause
exit /b 1
