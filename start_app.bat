@echo off
title Student Management System
cd /d "%~dp0"
netstat -ano | findstr ":5000" | findstr "LISTENING" >nul
if %errorlevel%==0 (
    start "" http://127.0.0.1:5000
    exit /b
)
start "" /b cmd /c "timeout /t 3 /nobreak >nul & start http://127.0.0.1:5000"
python app.py
pause
