@echo off
REM One-click launcher. Double-click to start the app.
REM A terminal opens, then visit the URL below in your browser.

cd /d "%~dp0"
echo ============================================================
echo   Chat With Your Docs  -  starting server...
echo   Make sure the Ollama app is running.
echo.
echo   Open:  http://localhost:8000
echo   (Keep this window open. Press Ctrl+C to stop.)
echo ============================================================
echo.
start "" http://localhost:8000
".venv\Scripts\python.exe" -m uvicorn api:app --host 127.0.0.1 --port 8000
pause
