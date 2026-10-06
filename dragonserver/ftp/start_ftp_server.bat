@echo off
chcp 65001 >nul
title 龙族 FTP Server
setlocal
REM 根目录按本 bat 所在位置推导（迁移目录不会失效）
set ROOT=%~dp0..
set PY=C:\Users\zhuxi\AppData\Local\Programs\Python\Python312\python.exe

REM 关闭 WorkBuddy 安全删除 shim：它把 os.remove 改走回收站，
REM 失败时抛 errno=None 的 OSError，会让 FTP 的 DELE 直接崩断连接。
set CODEBUDDY_SAFE_DELETE_ENABLED=0

echo =========================================
echo   龙族 FTP Server
echo   共享目录(ftproot) : %ROOT%\ftp\ftproot
echo   网站目录(site)    : %ROOT%\broadcast\site
echo   端口: 21
echo =========================================
echo   账号:
echo     admin  / Admin@1234  (读写) ftproot
echo     viewer / View@1234  (只读) ftproot
echo     web    / Web@1234   (读写) broadcast\site = 网站根目录
echo =========================================
echo.
"%PY%" "%ROOT%\ftp\ftp_server.py"
endlocal
pause
