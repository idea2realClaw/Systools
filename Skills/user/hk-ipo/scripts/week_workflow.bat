@echo off
REM 港股打新周次工作流脚本 (Windows)

setlocal enabledelayedexpansion

:: 脚本目录
set SCRIPT_DIR=%~dp0
set BASE_DIR=%SCRIPT_DIR%..

:main
if "%1"=="" goto :help

set COMMAND=%1
shift

if "%COMMAND%"=="init" goto :init
if "%COMMAND%"=="current" goto :current
if "%COMMAND%"=="list" goto :list
if "%COMMAND%"=="update" goto :update
if "%COMMAND%"=="info" goto :info

echo [31m错误: 未知命令 %COMMAND%[0m
goto :help

:init
python "%SCRIPT_DIR%init_new_week.py" %1
goto :end

:current
for /f %%i in ('python "%SCRIPT_DIR%get_current_week.py"') do set WEEK=%%i
echo [32m当前周次: Week !WEEK![0m
goto :end

:list
python "%SCRIPT_DIR%get_current_week.py" --list
goto :end

:update
if "%1"=="" (
    for /f %%i in ('python "%SCRIPT_DIR%get_current_week.py"') do set WEEK=%%i
    python "%SCRIPT_DIR%update_latest_week.py" !WEEK!
) else (
    python "%SCRIPT_DIR%update_latest_week.py" %1
)
goto :end

:info
python "%SCRIPT_DIR%get_current_week.py" --info
goto :end

:help
echo ====================================
echo 港股打新周次工作流
echo ====================================
echo.
echo 用法: %0 ^<命令^> [参数]
echo.
echo 命令:
echo   init ^<周次^>     初始化新周
echo   current        显示当前周次
echo   list            列出所有周次
echo   update ^<周次^>   更新到指定周
echo   info ^<周次^>     显示周次详细信息
echo.
echo 示例:
echo   %0 init 13              # 初始化 Week13
echo   %0 current              # 显示当前周次
echo   %0 list                 # 列出所有周次
echo   %0 update 13            # 更新到 Week13
echo   %0 info 13              # 显示 Week13 信息
echo.

:end
echo [32m完成[0m
endlocal
