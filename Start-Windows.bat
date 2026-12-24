@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  py -3.12 -m venv .venv || goto error
)
if not exist ".venv\installed" (
  ".venv\Scripts\python.exe" -m pip install -r requirements.txt || goto error
  echo ready>".venv\installed"
)
if not exist "web\out\index.html" (
  pushd web
  call npm ci || goto error
  call npm run build || goto error
  popd
)
echo Open http://127.0.0.1:8000 in your browser when the server is ready.
".venv\Scripts\python.exe" -m uvicorn app.main:app --host 127.0.0.1 --port 8000
if errorlevel 1 goto error
exit /b 0
:error
echo Setup failed. Check Python 3.12 with the py launcher, your connection and port 8000.
pause
exit /b 1
