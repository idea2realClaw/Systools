#!/usr/bin/env python3
"""
OpenClaw Launcher - 检查并启动 GenieAPIService + OpenClaw Gateway

功能：
1. 检查 GenieAPIService (http://0.0.0.0:8910) 是否已运行
2. 如果未运行，启动 GenieAPIService
3. 检查 OpenClaw Gateway (http://127.0.0.1:18789) 是否已运行
4. 如果未运行，启动 OpenClaw Gateway
5. 打开 OpenClaw Dashboard
"""

import subprocess
import sys
import time
import urllib.request
import urllib.error
import json
import os
import socket
import traceback

# Windows: 支持 DETACHED_PROCESS 和 CREATE_NO_WINDOW
if sys.platform == "win32":
    import ctypes
    DETACHED_PROCESS = 0x00000008
    CREATE_NO_WINDOW = 0x08000000

# ============ 配置 ============
# 监听地址（仅用于显示）
GENIE_BIND = "0.0.0.0"
# 连接测试地址
GENIE_HOST = "127.0.0.1"
GENIE_PORT = 8910
GENIE_WORK_DIR = r"D:\DiskD\GitHub\QAIBuilder\downloads"
GENIE_EXE = r".\GenieAPIService_v2.3.7\GenieAPIService.exe"
GENIE_CONFIG = r"models\Qwen2.0-7B-SSD\config.json"
GENIE_ARGS = ["-c", GENIE_CONFIG, "-l", "-n", "-1"]

OPENCLAW_HOST = "127.0.0.1"
OPENCLAW_PORT = 18789

NODE_PATHS = [
    r"C:\Program Files\nodejs\node.exe",
]
NPM_GLOBAL = r"C:\Users\zhuxi\AppData\Roaming\npm"
OPENCLAW_BIN = os.path.join(NPM_GLOBAL, "openclaw.cmd")

# ============ 工具函数 ============

def check_port(host: str, port: int, timeout: float = 2.0) -> bool:
    """检查端口是否在监听"""
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except (socket.timeout, ConnectionRefusedError, OSError):
        return False


def check_genie_api() -> bool:
    """检查 GenieAPIService OpenAI 兼容接口是否可用"""
    try:
        url = f"http://{GENIE_HOST}:{GENIE_PORT}/v1/models"
        req = urllib.request.Request(url, method="GET")
        req.add_header("Authorization", "Bearer 123456")
        with urllib.request.urlopen(req, timeout=5) as resp:
            data = json.loads(resp.read().decode())
            return "data" in data
    except Exception:
        return False


def find_genie_process() -> bool:
    """查找 GenieAPIService 进程"""
    try:
        result = subprocess.run(
            ["tasklist", "/FI", "IMAGENAME eq GenieAPIService.exe", "/NH"],
            capture_output=True, text=True, timeout=10
        )
        return "GenieAPIService.exe" in result.stdout
    except Exception:
        return False


def start_genie_service() -> bool:
    """启动 GenieAPIService（后台独立窗口）"""
    exe_path = os.path.join(GENIE_WORK_DIR, GENIE_EXE.replace(".\\", ""))
    if not os.path.exists(exe_path):
        print(f"[ERROR] GenieAPIService.exe not found: {exe_path}")
        return False

    print(f"[INFO] Starting GenieAPIService...")
    print(f"       Work dir: {GENIE_WORK_DIR}")
    print(f"       Config:   {GENIE_CONFIG}")
    try:
        # 使用 cmd /c start 在新窗口中启动
        cmd = f'start "GenieAPIService" /D "{GENIE_WORK_DIR}" "{exe_path}"'
        for arg in GENIE_ARGS:
            cmd += f' {arg}'
        subprocess.Popen(
            cmd, shell=True, cwd=GENIE_WORK_DIR,
            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
        )
        return True
    except Exception as e:
        print(f"[ERROR] Failed to start GenieAPIService: {e}")
        return False


def kill_openclaw_gateway():
    """停止已有 OpenClaw Gateway 进程（占用端口的进程）"""
    try:
        result = subprocess.run(
            ["netstat", "-ano"],
            capture_output=True, text=True, timeout=10
        )
        for line in result.stdout.splitlines():
            if f":{OPENCLAW_PORT}" in line and "LISTENING" in line:
                parts = line.strip().split()
                pid = parts[-1]
                print(f"[INFO] Killing existing gateway process PID={pid}")
                subprocess.run(
                    ["taskkill", "/F", "/PID", pid],
                    capture_output=True, timeout=10
                )
                time.sleep(2)
                return
    except Exception:
        pass


def find_openclaw_cmd() -> str:
    """查找 openclaw 可执行文件路径"""
    if os.path.exists(OPENCLAW_BIN):
        return OPENCLAW_BIN
    # 尝试 PATH 查找
    for path in os.environ.get("PATH", "").split(";"):
        cmd = os.path.join(path.strip(), "openclaw.cmd")
        if os.path.exists(cmd):
            return cmd
        cmd = os.path.join(path.strip(), "openclaw")
        if os.path.exists(cmd):
            return cmd
    return ""


def start_openclaw_gateway() -> bool:
    """启动 OpenClaw Gateway（使用 dashboard 命令，同时自动打开浏览器）"""
    openclaw_cmd = find_openclaw_cmd()

    # 设置环境变量
    env = os.environ.copy()
    path = env.get("PATH", "")
    if NPM_GLOBAL not in path:
        env["PATH"] = path + ";" + NPM_GLOBAL
    for node_path in NODE_PATHS:
        node_dir = os.path.dirname(node_path)
        if node_dir not in path:
            env["PATH"] = env["PATH"] + ";" + node_dir
    env["OPENCLAW_HOME"] = r"C:\Users\zhuxi\.openclaw"

    if openclaw_cmd.endswith("openclaw.cmd"):
        args = [openclaw_cmd, "dashboard"]
    else:
        args = ["openclaw", "dashboard"]

    print(f"[INFO] Starting MiniClaw (dashboard + gateway)...")
    print(f"       Command: {' '.join(args)}")

    try:
        subprocess.Popen(
            args, shell=True, env=env,
            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
        )
        return True
    except Exception as e:
        print(f"[ERROR] Failed to start OpenClaw: {e}")
        return False


def open_dashboard():
    """打开 OpenClaw Dashboard"""
    import webbrowser
    dashboard_url = f"http://{OPENCLAW_HOST}:{OPENCLAW_PORT}"
    print(f"[INFO] Opening Dashboard: {dashboard_url}")
    webbrowser.open(dashboard_url)


def wait_for_service(host: str, port: int, name: str, max_wait: int = 60, check_interval: int = 3) -> bool:
    """等待服务启动"""
    print(f"[INFO] Waiting for {name} to be ready (max {max_wait}s)...")
    elapsed = 0
    while elapsed < max_wait:
        if check_port(host, port):
            print(f"[OK]   {name} is ready on {host}:{port} ({elapsed}s)")
            return True
        time.sleep(check_interval)
        elapsed += check_interval
        print(f"[...]  Still waiting... ({elapsed}s)")
    print(f"[WARN] {name} did not start within {max_wait}s")
    return False


# ============ 主流程 ============

def main():
    print("=" * 60)
    print("  MiniClaw Launcher (OpenClaw + QNN Local Model)")
    print("=" * 60)

    # ---------- Step 1: GenieAPIService ----------
    print()
    print("[Step 1/3] GenieAPIService (OpenAI-compatible LLM service)")
    print("-" * 60)

    genie_running = check_genie_api()
    if genie_running:
        print(f"[OK]   GenieAPIService is already running at http://{GENIE_BIND}:{GENIE_PORT}")
    elif find_genie_process():
        print("[WARN] GenieAPIService process found but API not responding yet")
        print("[INFO] Waiting for API to become ready...")
        if wait_for_service(GENIE_HOST, GENIE_PORT, "GenieAPIService", max_wait=30):
            genie_running = True
    else:
        print(f"[--]   GenieAPIService not running at http://{GENIE_BIND}:{GENIE_PORT}")
        if start_genie_service():
            if wait_for_service(GENIE_HOST, GENIE_PORT, "GenieAPIService", max_wait=60):
                genie_running = True
            else:
                print("[ERROR] GenieAPIService failed to start within timeout")
                print("        Please check the GenieAPIService window for errors")
        else:
            print("[ERROR] Could not start GenieAPIService")

    if not genie_running:
        print()
        print("[STOP] Cannot proceed without GenieAPIService")
        print("       GenieAPIService provides the local LLM backend")
        sys.exit(1)

    # ---------- Step 2: OpenClaw Gateway ----------
    print()
    print("[Step 2/3] OpenClaw Gateway")
    print("-" * 60)

    openclaw_running = check_port(OPENCLAW_HOST, OPENCLAW_PORT)
    if openclaw_running:
        print(f"[OK]   OpenClaw Gateway is already running at http://{OPENCLAW_HOST}:{OPENCLAW_PORT}")
        print("[INFO] Opening Dashboard...")
        open_dashboard()
    else:
        print(f"[--]   OpenClaw Gateway not running at http://{OPENCLAW_HOST}:{OPENCLAW_PORT}")
        # 先杀掉可能残留的进程
        kill_openclaw_gateway()
        if start_openclaw_gateway():
            if wait_for_service(OPENCLAW_HOST, OPENCLAW_PORT, "OpenClaw Gateway", max_wait=30):
                openclaw_running = True
            else:
                print("[WARN] OpenClaw Gateway did not respond within timeout")
                print("       It may still be starting, check the browser")
        else:
            print("[ERROR] Could not start OpenClaw Gateway")

    # ---------- Step 3: Dashboard ----------
    print()
    print("[Step 3/3] Dashboard")
    print("-" * 60)

    if openclaw_running:
        print(f"[OK]   Dashboard opened by openclaw dashboard command")
        print(f"       URL: http://{OPENCLAW_HOST}:{OPENCLAW_PORT}")
    else:
        # dashboard 命令即使 gateway 还没完全就绪也会打开浏览器
        print(f"[WARN] Gateway not confirmed running yet")
        print(f"       openclaw dashboard was launched, check browser")
        open_dashboard()

    # ---------- Summary ----------
    print()
    print("=" * 60)
    print("  Summary")
    print("=" * 60)
    print(f"  MiniClaw ({GENIE_BIND}:{GENIE_PORT}/v1 + {OPENCLAW_HOST}:{OPENCLAW_PORT})")
    print("=" * 60)


if __name__ == "__main__":
    main()
