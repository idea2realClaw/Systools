#!/usr/bin/env python3
"""获取远程服务器的详细系统信息。"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from ssh_client import SSHClient


def run(client, command, fallback="获取失败"):
    success, msg, stdout, stderr, code = client.exec_command(command)
    if success and code == 0:
        return stdout.strip()
    return fallback


def main():
    client = SSHClient()
    print("=" * 50)
    print("服务器系统信息")
    print("=" * 50)
    print(f"服务器: {client.username}@{client.host}:{client.port}\n")

    info = {
        "server": client.safe_config(),
        "hostname": run(client, "hostname"),
        "system": run(client, "uname -a"),
        "os": run(client, "cat /etc/os-release | grep PRETTY_NAME | cut -d'\"' -f2"),
        "uptime": run(client, "uptime -p"),
        "public_ip": run(client, "curl -s ifconfig.me 2>/dev/null || wget -qO- ifconfig.me 2>/dev/null || echo unknown"),
        "disk": run(client, "df -h / | tail -1"),
        "memory": run(client, "free -h | grep Mem"),
        "cpu": run(client, "cat /proc/cpuinfo | grep 'model name' | head -1 | cut -d':' -f2"),
    }
    client.close()

    print("主机名:", info["hostname"])
    print("操作系统:", info["os"])
    print("内核信息:", info["system"])
    print("运行时间:", info["uptime"])
    print("公网 IP:", info["public_ip"])
    print("磁盘:", info["disk"])
    print("内存:", info["memory"])
    print("CPU:", info["cpu"])
    print("\n--- JSON ---")
    print(json.dumps(info, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
