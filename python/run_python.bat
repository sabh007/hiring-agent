@echo off
title AI Resume - Python FastAPI Service
cd /d "%~dp0"

echo ===================================================
echo   AI Resume Shortlisting System - Python AI Service
echo ===================================================
echo.

:: Check Python installation
python --version >nul 2>&1
if %errorlevel% neq 0 (
    echo [ERROR] Python 3.10+ is required but not found in PATH.
    echo Please install Python and try again.
    pause
    exit /b 1
)

:: Set up virtual environment if it doesn't exist
if not exist .venv (
    echo Creating Python Virtual Environment (.venv)...
    python -m venv .venv
    if %errorlevel% neq 0 (
        echo [ERROR] Failed to create virtual environment.
        pause
        exit /b 1
    )
)

echo Activating Virtual Environment...
call .venv\Scripts\activate.bat

echo Upgrading pip and installing dependencies...
python -m pip install --upgrade pip
pip install -r requirements.txt
if %errorlevel% neq 0 (
    echo [WARNING] Some dependencies failed to install.
    echo Please verify requirements.txt and your internet connection.
)

echo.
echo Starting FastAPI Service on http://localhost:8082 ...
echo Press Ctrl+C to terminate the server.
echo.
uvicorn app.main:app --host 0.0.0.0 --port 8082 --reload

pause
