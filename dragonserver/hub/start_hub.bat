@echo off
chcp 65001 >nul
title 🐉 龙族共享知识库 - 龙竹节点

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

echo 📍 Tailscale IP: %TS_IP%
echo 📁 共享目录:   %SHARE_DIR%
echo 🌐 内网地址:   http://%TS_IP%:3001
echo 🌐 外网地址:   https://weworkwos.tailf2b74d.ts.net/hub
echo.
echo 💡 其他徒弟配置（内网）: python dragon_sync.py config set server http://%TS_IP%:3001
echo.
echo 🔓 确保 Hub 的公网 /hub 挂载存在（不触碰根目录，根已让给广播网站）...
"%TS_PATH%" funnel --bg --set-path=/hub/ http://localhost:3001 --yes 2>nul
if %ERRORLEVEL% equ 0 (echo ✅ /hub 挂载已就绪) else (echo ⚠️ 挂载失败，仅内网可访问)
echo.
echo 开始启动 Hub 服务...
cd /d "%ROOT%\hub"
"%PY%" sharing_server.py
echo.
echo 📝 服务器已停止（如需关闭 Funnel 运行: tailscale funnel off）
pause
