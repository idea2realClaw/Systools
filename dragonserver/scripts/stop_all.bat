@echo off
chcp 65001 >nul
setlocal enabledelayedexpansion
title 🐉 龙族服务统一停止器
set ROOT=D:\Github\Systools\dragonserver
REM 统一临时目录（PID 文件在此），师父规定临时文件一律只在 D:\tmp
if not defined DRAGON_TMP set DRAGON_TMP=D:\tmp

echo =========================================
echo   🐉 龙族服务统一停止
echo =========================================
for %%f in (hub ftp webui web) do (
  set PIDFILE=%DRAGON_TMP%\%%f.pid
  if exist "!PIDFILE!" (
    set /p PID=<"!PIDFILE!"
    if defined PID (
      taskkill /PID !PID! /F 2>nul && echo  ✅ 已停止 %%f (PID !PID!) || echo  ⚠️ 停止 %%f 失败（可能已退出）
    )
    del "!PIDFILE!" 2>nul
  ) else (
    echo  ℹ️  %%f.pid 不存在，可能未运行
  )
)
echo.
echo 完成。如需重新启动请运行 scripts\start_all.bat
pause
