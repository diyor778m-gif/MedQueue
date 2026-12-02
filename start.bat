@echo off
cd /d "%~dp0"
title MedQueue

if not exist "venv\Scripts\python.exe" (
    echo Creating virtual environment...
    py -3.12 -m venv venv
    if errorlevel 1 goto error
)

echo Installing dependencies...
venv\Scripts\python.exe -m pip install -r requirements.txt
if errorlevel 1 goto error

if not exist "clinic.db" (
    echo Creating demo database...
    venv\Scripts\python.exe seed.py
    if errorlevel 1 goto error
)

echo Starting MedQueue...
start "" cmd /c "timeout /t 5 /nobreak >nul & start http://127.0.0.1:8000"

venv\Scripts\python.exe -m uvicorn main:app --host 127.0.0.1 --port 8000

pause
exit /b

:error
echo Startup failed. Check the error above.
pause
exit /b 1