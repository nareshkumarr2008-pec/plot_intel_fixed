@echo off
cd /d "%~dp0fetcher"
set PYTHONUTF8=1
if not exist .env copy .env.example .env
echo Document fetcher on http://localhost:8001  (Patta, FMB, EC) - keep this window open.
python -m uvicorn main:app --port 8001
pause
