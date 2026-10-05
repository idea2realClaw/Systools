@echo off
chcp 65001 >nul
title 🐉 龙族服务统一启动器
set ROOT=D:\Github\Systools\dragonserver
set PY_HUB=C:\Users\zhuxi\.workbuddy\binaries\python\versions\3.13.12\python.exe
set PY_FTP=C:\Users\zhuxi\AppData\Local\Programs\Python\Python312\python.exe
set PY_UI=C:\Users\zhuxi\.workbuddy\binaries\python\versions\3.13.12\python.exe

echo =========================================
echo   🐉 龙族服务统一启动
echo =========================================
echo  [1/4] 启动 龙族Hub  (3001) ...
start "" /B "%PY_HUB%" "%ROOT%\hub\sharing_server.py"
echo  [2/4] 启动 龙族FTP  (21) ...
start "" /B "%PY_FTP%" "%ROOT%\ftp\ftp_server.py"
echo  [3/4] 启动 监控面板 (8080) ...
start "" /B "%PY_UI%" "%ROOT%\webui\server.py"
echo  [4/4] 启动 龙族广播网站 (缺省Web, 80) ...
if not defined WEB_PORT set WEB_PORT=80
start "" /B "%PY_UI%" "%ROOT%\broadcast\server.py"
echo.
echo ✅ 全部已启动（后台运行）
echo 🌐 监控面板:      http://localhost:8080
echo 📁 Hub 共享库:    http://localhost:3001
echo 📂 FTP 服务器:    ftp://localhost:21
echo 📰 广播网站(镜像): http://localhost:%WEB_PORT%/
echo.
echo 停止请运行 scripts\stop_all.bat
echo 按任意键关闭本窗口（服务继续后台运行）...
if not defined NOPAUSE pause >nul
