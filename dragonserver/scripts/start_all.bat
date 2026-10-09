@echo off
chcp 65001 >nul
title Longzu Services Launcher
set ROOT=D:\Github\Systools\dragonserver
set PY_HUB=C:\Users\zhuxi\.workbuddy\binaries\python\versions\3.13.12\python.exe
set PY_FTP=C:\Users\zhuxi\AppData\Local\Programs\Python\Python312\python.exe
set PY_UI=C:\Users\zhuxi\.workbuddy\binaries\python\versions\3.13.12\python.exe

REM webui 维护界面登录账号（对应 server.py 的 WEBUI_USER/WEBUI_PASS）
set WEBUI_USER=admin
set WEBUI_PASS=dragon

REM Tailscale 可执行文件路径（用于 Funnel 公网暴露）
where tailscale >nul 2>&1
if %ERRORLEVEL% neq 0 (
    set "TS_PATH=C:\Program Files\Tailscale\tailscale.exe"
) else (
    set "TS_PATH=tailscale"
)

REM Disable WorkBuddy safe-delete shim for all services.
REM It routes os.remove to the Recycle Bin; on failure it raises OSError,
REM which breaks FTP DELE and Hub DELETE. Keep this OFF for the servers.
set CODEBUDDY_SAFE_DELETE_ENABLED=0
REM Unified temp dir (PID files live here). See project convention: D:\tmp only.
if not defined DRAGON_TMP set DRAGON_TMP=D:\tmp

echo =========================================
echo   Longzu services - start
echo =========================================
echo  [1/4] Hub        (3001) ...
start "" /B "%PY_HUB%" "%ROOT%\hub\sharing_server.py"
echo  [2/4] FTP        (21) ...
start "" /B "%PY_FTP%" "%ROOT%\ftp\ftp_server.py"
echo  [3/4] Monitor    (8080) ...
start "" /B "%PY_UI%" "%ROOT%\webui\server.py"
echo  [4/4] Broadcast  (80) ...
if not defined WEB_PORT set WEB_PORT=80
start "" /B "%PY_UI%" "%ROOT%\broadcast\server.py"

REM 将 8080 监控面板经 Tailscale Funnel 以路径分流方式暴露到公网 /webui/
REM 目标地址带 /webui 路径，使 Funnel 转发时保留 /webui 前缀；server.py 自行剥除该前缀再路由。
REM （注意：Tailscale Funnel 的 --set-path=/webui/ 默认会剥除该前缀，故目标必须写成 .../webui 才能保留。）
echo  [*] Exposing Monitor via Funnel /webui/ ...
"%TS_PATH%" funnel --bg --set-path=/webui/ http://localhost:8080/webui 2>nul
if %ERRORLEVEL% equ 0 (echo OK: public at https://weworkwos.tailf2b74d.ts.net/webui/) else (echo WARN: Funnel mount failed, LAN only)

REM 兼容旧书签/直链 /webmgr -> 后端 8080/webmgr（server.py 再 302 到 /webui/webmgr）。
REM 目标带 /webmgr 路径，使 Funnel 转发时保留 /webmgr 前缀。
echo  [*] Exposing legacy /webmgr -> /webui/webmgr via Funnel ...
"%TS_PATH%" funnel --bg --set-path=/webmgr http://localhost:8080/webmgr 2>nul
if %ERRORLEVEL% equ 0 (echo OK: legacy https://weworkwos.tailf2b74d.ts.net/webmgr redirects to /webui/webmgr) else (echo WARN: /webmgr Funnel mount failed)

echo.
echo  Started in background.
echo  Monitor:      http://localhost:8080
echo  Monitor(Pub): https://weworkwos.tailf2b74d.ts.net/webui/
echo  Hub:          http://localhost:3001
echo  FTP:          ftp://localhost:21
echo  Broadcast:    http://localhost:%WEB_PORT%/
echo.
echo  To stop, run scripts\stop_all.bat
if not defined NOPAUSE pause >nul
