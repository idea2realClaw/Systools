@echo off
chcp 65001 >nul
title 龙族 FTP Server
set PY=C:\Users\zhuxi\AppData\Local\Programs\Python\Python312\python.exe
echo =========================================
echo   龙族 FTP Server
echo   共享目录: D:\Github\dragonserver\ftp\ftproot
echo   端口: 21
echo =========================================
echo.
"%PY%" "D:\Github\dragonserver\ftp\ftp_server.py"
pause
