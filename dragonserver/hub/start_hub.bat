@echo off
chcp 65001 >nul
title Longzu Share Hub - Longzhu node

set ROOT=D:\Github\Systools\dragonserver
set SHARE_DIR=%ROOT%\hub\data
set PY=C:\Users\zhuxi\.workbuddy\binaries\python\versions\3.13.12\python.exe

if not exist "%SHARE_DIR%\memory" mkdir "%SHARE_DIR%\memory"
if not exist "%SHARE_DIR%\skills" mkdir "%SHARE_DIR%\skills"
if not exist "%SHARE_DIR%\resources" mkdir "%SHARE_DIR%\resources"
if not exist "%SHARE_DIR%\logs" mkdir "%SHARE_DIR%\logs"
if not exist "%SHARE_DIR%\upload" mkdir "%SHARE_DIR%\upload"

where tailscale >nul 2>&1
if %ERRORLEVEL% neq 0 (
    set "TS_PATH=C:\Program Files\Tailscale\tailscale.exe"
) else (
    set "TS_PATH=tailscale"
)
for /f "tokens=1" %%a in ('"%TS_PATH%" ip -4 2^>nul') do set TS_IP=%%a

echo Tailscale IP: %TS_IP%
echo Share dir:    %SHARE_DIR%
echo LAN URL:      http://%TS_IP%:3001
echo Public URL:   https://weworkwos.tailf2b74d.ts.net/hub
echo.
echo Other members (LAN): python dragon_sync.py config set server http://%TS_IP%:3001
echo.
echo Ensuring Hub public /hub mount (root is reserved for the broadcast site)...
"%TS_PATH%" funnel --bg --set-path=/hub/ http://localhost:3001 --yes 2>nul
if %ERRORLEVEL% equ 0 (echo OK: /hub mount ready) else (echo WARN: mount failed, LAN only)
echo.
echo Starting Hub service...
cd /d "%ROOT%\hub"
"%PY%" sharing_server.py
echo.
echo Server stopped (to close Funnel run: tailscale funnel off)
pause
