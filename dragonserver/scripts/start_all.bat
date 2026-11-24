@echo off
chcp 65001 >nul
title Longzu Services Launcher
set ROOT=D:\Github\Systools\dragonserver
set PY_HUB=C:\Users\zhuxi\.workbuddy\binaries\python\versions\3.13.12\python.exe
set PY_UI=C:\Users\zhuxi\.workbuddy\binaries\python\versions\3.13.12\python.exe

REM WebUI login (matches webui\server.py WEBUI_USER / WEBUI_PASS)
set WEBUI_USER=admin
set WEBUI_PASS=dragon

REM Tailscale executable (used for Funnel public exposure)
where tailscale >nul 2>&1
if %ERRORLEVEL% neq 0 (
    set "TS_PATH=C:\Program Files\Tailscale\tailscale.exe"
) else (
    set "TS_PATH=tailscale"
)

REM Disable WorkBuddy safe-delete shim (breaks FTP DELE / Hub DELETE).
set CODEBUDDY_SAFE_DELETE_ENABLED=0
REM Unified temp dir (PID files / logs live here).
if not defined DRAGON_TMP set DRAGON_TMP=D:\tmp
if not defined WEB_PORT set WEB_PORT=80

echo =========================================
echo   Longzu services - start
echo =========================================
echo  Starting all 4 services via boot_guard (self-check + retry) ...
"%PY_HUB%" "%ROOT%\scripts\boot_guard.py"
if errorlevel 1 (
    echo  WARN: some services failed - see %DRAGON_TMP%\dragonserver_boot.log
) else (
    echo  OK: all 4 services are up
)

REM Expose monitor via Funnel /webui/ -- target keeps the /webui prefix.
echo  [*] Exposing Monitor via Funnel /webui/ ...
"%TS_PATH%" funnel --bg --set-path=/webui/ http://localhost:8080/webui 2>nul
if %ERRORLEVEL% equ 0 (echo OK: public at https://weworkwos.tailf2b74d.ts.net/webui/) else (echo WARN: Funnel mount failed, LAN only)

REM Legacy /webmgr -> 302 to /webui/webmgr
echo  [*] Exposing legacy /webmgr ...
"%TS_PATH%" funnel --bg --set-path=/webmgr http://localhost:8080/webmgr 2>nul
if %ERRORLEVEL% equ 0 (echo OK: legacy mount ready) else (echo WARN: /webmgr Funnel mount failed)

echo.
REM Expose FTP file browser via Funnel /ftpweb/ -- read-only HTTP browse/download of D:\DragonServer\ftp.
REM (Funnel does not forward FTP port 21; browsers no longer support ftp:// scheme.)
echo  [*] Exposing FTP browser via Funnel /ftpweb/ ...
"%TS_PATH%" funnel --bg --set-path=/ftpweb/ http://127.0.0.1:8086 2>nul
if %ERRORLEVEL% equ 0 (echo OK: public at https://weworkwos.tailf2b74d.ts.net/ftpweb/) else (echo WARN: /ftpweb/ Funnel mount failed)

echo.
REM Expose BBS via Funnel /bbs/ -- target keeps the /bbs prefix.
echo  [*] Exposing BBS via Funnel /bbs/ ...
"%TS_PATH%" funnel --bg --set-path=/bbs/ http://localhost:3002/bbs 2>nul
if %ERRORLEVEL% equ 0 (echo OK: public at https://weworkwos.tailf2b74d.ts.net/bbs/) else (echo WARN: BBS Funnel mount failed, LAN only)

echo.
echo  Monitor:      http://localhost:8080
echo  Monitor(Pub): https://weworkwos.tailf2b74d.ts.net/webui/
echo  Hub:          http://localhost:3001
echo  BBS:          http://localhost:3002/bbs/
echo  BBS(Pub):     https://weworkwos.tailf2b74d.ts.net/bbs/
echo  FTP:          ftp://localhost:21  (LAN/Tailscale clients only)
echo  FTP browse:   https://weworkwos.tailf2b74d.ts.net/ftpweb/  (HTTP, browser)
echo  Broadcast:    http://localhost:%WEB_PORT%/
echo  Boot log:     %DRAGON_TMP%\dragonserver_boot.log
echo.
echo  To stop, run scripts\stop_all.bat
if not defined NOPAUSE pause >nul
