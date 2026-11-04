@echo off
cd /d "%~dp0"
echo Installing the map libraries (one time)...
python -m pip install pyarrow shapely numpy pypdf
echo Installing the document fetcher libraries and Chromium (one time)...
python -m pip install -r fetcher\requirements.txt
python -m playwright install chromium
if not exist fetcher\.env copy fetcher\.env.example fetcher\.env
echo.
echo Done. Next: double-click start_all.bat
pause
