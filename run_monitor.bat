@echo off
REM Double-click this file to run the arXiv Research Monitor agent.
REM It runs the agent, then keeps the window open so you can read the output.

cd /d "%~dp0"
python monitor.py

echo.
echo ----------------------------------------
echo Done. Press any key to close this window.
pause >nul
