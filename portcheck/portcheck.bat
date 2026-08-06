@echo off
title portcheck
if not exist "d:/.venv/Scripts/python.exe" (
    echo [ERROR] venv not found at d:/.venv. Run createvenv first.
    echo [INFO] Press any key to close this window...
    pause
    exit /b 1
)
"d:/.venv/Scripts/python.exe" "%~dp0portcheck.py" %*
echo [INFO] Press any key to close this window...
pause
