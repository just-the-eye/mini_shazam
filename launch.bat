@echo off
setlocal enabledelayedexpansion

echo === Mini Shazam Offline ===
echo.

where python3 >nul 2>nul
if %ERRORLEVEL% equ 0 (
    set PYTHON=python3
) else (
    where python >nul 2>nul
    if %ERRORLEVEL% equ 0 (
        set PYTHON=python
    ) else (
        echo ERROR: Python not found. Install Python 3.12+ from https://python.org
        pause
        exit /b 1
    )
)

%PYTHON% --version

if not exist "venv" (
    echo Creating virtual environment...
    %PYTHON% -m venv venv
)

call venv\Scripts\activate.bat

echo Installing dependencies...
pip install --quiet --upgrade pip setuptools wheel

pip install --quiet scipy numpy soundfile sounddevice audioread flask 2>nul

where kivy >nul 2>nul
%PYTHON% -c "import kivy" 2>nul
if %ERRORLEVEL% equ 0 (
    echo Kivy OK - starting GUI
    echo Starting Mini Shazam Offline...
    %PYTHON% main.py
    goto :end
)

%PYTHON% -c "import flask" 2>nul
if %ERRORLEVEL% equ 0 (
    echo Starting Mini Shazam Offline (web UI^)...
    echo Open http://127.0.0.1:8080 in your browser
    echo.
    %PYTHON% server.py
    goto :end
)

echo Starting in CLI test mode...
echo.
%PYTHON% test_cli.py

:end
pause
