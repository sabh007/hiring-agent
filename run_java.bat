@echo off
title AI Resume - Java Ingestion Service
cd /d "%~dp0"

echo ===================================================
echo   AI Resume Shortlisting System - Java Service
echo ===================================================
echo.

:: Check Java installation
java -version >nul 2>&1
if %errorlevel% neq 0 (
    echo [ERROR] JDK 21 is required but Java was not found in PATH.
    echo Please install JDK 21 and try again.
    pause
    exit /b 1
)

:: Validate Java Version (Must be 21+)
for /f "tokens=3" %%g in ('java -version 2^>^&1 ^| findstr /i "version"') do (
    set JAVA_VER=%%g
)
:: strip quotes
set JAVA_VER=%JAVA_VER:"=%

echo Detected Java Version: %JAVA_VER%
echo.

echo Starting Gradle BootRun...
call gradlew.bat bootRun

pause
