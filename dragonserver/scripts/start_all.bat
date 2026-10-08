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
echo.
echo  Started in background.
echo  Monitor:      http://localhost:8080
echo  Hub:          http://localhost:3001
echo  FTP:          ftp://localhost:21
echo  Broadcast:    http://localhost:%WEB_PORT%/
echo.
echo  To stop, run scripts\stop_all.bat
if not defined NOPAUSE pause >nul
