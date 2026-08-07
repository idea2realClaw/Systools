@echo off
setlocal EnableDelayedExpansion
cd /d "%~dp0"
title portrelease

REM Locate the venv python. Prefer SYSTOOLS_VENV override, then a .venv next
REM to this script's parent directory (repo root), then the current directory.
if defined SYSTOOLS_VENV (
    set "VENV_PYTHON=!SYSTOOLS_VENV!\Scripts\python.exe"
) else (
    set "VENV_PYTHON=%~dp0..\.venv\Scripts\python.exe"
)

if not exist "!VENV_PYTHON!" (
    echo [ERROR] venv python not found at !VENV_PYTHON!
    echo [INFO] Run createvenv or set SYSTOOLS_VENV to an existing venv path.
    echo [INFO] Press any key to close this window...
    pause
    exit /b 1
)

"!VENV_PYTHON!" "%~dp0portrelease.py" %*
echo [INFO] Press any key to close this window...
pause
