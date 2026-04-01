@echo off
title Adversarial Video Processor

echo ========================================
echo   Adversarial Video Processor
echo ========================================
echo.

REM Check Python
python --version >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Python is not installed!
    echo Install Python from https://www.python.org/
    pause
    exit /b 1
)

REM Check Node.js
node --version >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Node.js is not installed!
    echo Install Node.js from https://nodejs.org/
    pause
    exit /b 1
)

REM Check FFmpeg
ffmpeg -version >nul 2>&1
if errorlevel 1 (
    echo [ERROR] FFmpeg is not installed!
    echo FFmpeg is required for video processing.
    echo.
    echo Run install_ffmpeg.bat for installation instructions.
    pause
    exit /b 1
)

echo [1/4] Checking Python virtual environment...
if not exist "backend\venv" (
    echo Creating virtual environment...
    cd backend
    python -m venv venv
    cd ..
)

echo [2/4] Checking backend dependencies...
cd backend
call venv\Scripts\activate.bat
python -c "import fastapi, uvicorn, cv2, numpy" >nul 2>&1
if errorlevel 1 (
    echo Installing backend dependencies...
    pip install -q fastapi uvicorn python-multipart opencv-python numpy Pillow scipy aiofiles
)
cd ..

echo [3/4] Checking frontend dependencies...
cd frontend
if not exist "node_modules" (
    echo Installing frontend dependencies...
    call npm install
)
cd ..

echo [4/4] Starting servers...
echo.
echo Backend: http://localhost:8000
echo Frontend: http://localhost:3000
echo.
echo Press Ctrl+C in both windows to stop
echo.

REM Start backend
start "Backend Server" cmd /k "cd /d "%~dp0backend" && venv\Scripts\activate.bat && python -m uvicorn main:app --reload --host 0.0.0.0 --port 8000"

REM Wait for backend to start
timeout /t 3 /nobreak >nul

REM Start frontend
start "Frontend Server" cmd /k "cd /d "%~dp0frontend" && npm start"

echo.
echo Servers are starting...
echo Browser will open automatically in a few seconds.
echo.
pause
