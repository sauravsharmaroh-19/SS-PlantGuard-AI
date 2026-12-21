@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  py -3.11 -m venv .venv || python -m venv .venv
  if errorlevel 1 goto failed
)
".venv\Scripts\python.exe" -m pip install -r requirements-model.txt
if errorlevel 1 goto failed
echo Open http://127.0.0.1:5000
".venv\Scripts\python.exe" app.py
pause
exit /b
:failed
echo Setup failed. Check Python 3.11 and internet access.
pause
exit /b 1
