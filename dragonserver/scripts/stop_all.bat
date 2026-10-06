@echo off
chcp 65001 >nul
setlocal enabledelayedexpansion
title Longzu Services Stopper
set ROOT=D:\Github\Systools\dragonserver
REM Unified temp dir (PID files live here). See project convention: D:\tmp only.
if not defined DRAGON_TMP set DRAGON_TMP=D:\tmp

echo =========================================
echo   Longzu services - stop
echo =========================================
for %%f in (hub ftp webui web) do call :stopone %%f
echo.
echo Done. To restart run scripts\start_all.bat
if not defined NOPAUSE pause >nul
exit /b 0

:stopone
set "PIDFILE=%DRAGON_TMP%\%~1.pid"
if not exist "%PIDFILE%" goto :notfound
set "PID="
set /p PID=<"%PIDFILE%"
if not defined PID goto :empty
taskkill /PID !PID! /F >nul 2>nul
if errorlevel 1 goto :failed
echo   [ok]   stopped %~1  (PID !PID!)
del "%PIDFILE%" >nul 2>nul
exit /b 0

:notfound
echo   [skip] %~1.pid not found - maybe not running
exit /b 0

:empty
echo   [skip] %~1.pid is empty
del "%PIDFILE%" >nul 2>nul
exit /b 0

:failed
echo   [warn] could not stop %~1 (PID !PID!) - maybe already exited
del "%PIDFILE%" >nul 2>nul
exit /b 0
