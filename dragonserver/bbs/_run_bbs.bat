@echo off
REM Dragon BBS persistent launcher (invoked by user-level scheduled task DragonBBS).
set "DRAGON_TMP=D:\tmp"
set "DRAGON_ROOT=D:\DragonServer"
set "BBS_BASE_PATH=/bbs"
set "PYTHONIOENCODING=utf-8"
set "PYTHONUNBUFFERED=1"
"C:\Users\zhuxi\.workbuddy\binaries\python\versions\3.13.12\python.exe" "D:\Github\Systools\dragonserver\bbs\bbs_server.py"
