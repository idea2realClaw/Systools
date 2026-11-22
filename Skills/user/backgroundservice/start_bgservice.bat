@echo off
chcp 65001 >nul
echo.
echo ============================================
echo   龙竹后台监控服务
echo ============================================
echo   仪表盘: http://localhost:8765/
echo   API:   http://localhost:8765/api/status
echo ============================================
echo.
cd /d D:\ClawData\WorkBuddy
python backgroundservice.py --port 8765
pause
