@echo off
chcp 65001 > nul
echo.
echo  ============================================
echo   GreenLife Pro - Plant Care App
echo  ============================================
echo.
echo  Starting server...
cd /d "%~dp0"
set PYTHONIOENCODING=utf-8
start "" "http://localhost:5000"
python run.py
pause
