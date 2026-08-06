@echo off
title createvenv
where python >nul 2>&1
if errorlevel 1 (
    echo [ERROR] python not found on PATH.
    echo [INFO] Press any key to close this window...
    pause
    exit /b 1
)
python "%~dp0createvenv.py" %*
echo [INFO] Press any key to close this window...
pause
