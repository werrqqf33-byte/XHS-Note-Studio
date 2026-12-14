@echo off
setlocal
cd /d "%~dp0"
where py >nul 2>nul
if errorlevel 1 (
    python -B studio.py
) else (
    py -3 -B studio.py
)
if errorlevel 1 (
    echo Python 3.11 or newer is required. See README.md for setup.
    pause
)
endlocal
