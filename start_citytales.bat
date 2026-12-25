@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo ======================================================
echo   CityTales (童畫島) - Local Orchestrator Server
echo   Open: http://127.0.0.1:8787/
echo   Press Ctrl+C to stop.
echo ======================================================
python orchestrator\server.py --host 127.0.0.1 --port 8787
pause
