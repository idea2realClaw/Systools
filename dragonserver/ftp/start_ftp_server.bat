@echo off
chcp 65001 >nul
title Longzu FTP Server
setlocal
REM Root is derived from this bat's location (survives directory moves).
set ROOT=%~dp0..
set PY=C:\Users\zhuxi\AppData\Local\Programs\Python\Python312\python.exe

REM Disable WorkBuddy safe-delete shim: it routes os.remove to the Recycle Bin;
REM on failure it raises OSError, which breaks FTP DELE.
set CODEBUDDY_SAFE_DELETE_ENABLED=0

echo =========================================
echo   Longzu FTP Server
echo   Share dir (ftproot): %ROOT%\ftp\ftproot
echo   Site dir  (site)   : %ROOT%\broadcast\site
echo   Port: 21
echo =========================================
echo   Accounts:
echo     admin  / Admin@1234  (rw) ftproot
echo     viewer / View@1234   (ro) ftproot
echo     web    / Web@1234    (rw) broadcast\site = website root
echo =========================================
echo.
"%PY%" "%ROOT%\ftp\ftp_server.py"
endlocal
pause
