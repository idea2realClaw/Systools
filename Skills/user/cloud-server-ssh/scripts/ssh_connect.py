#!/usr/bin/env python3
"""SSH 连接测试脚本。"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from ssh_client import SSHClient


def main():
    print("=" * 50)
    print("SSH 连接测试")
    print("=" * 50)

    client = SSHClient()
    print(f"服务器: {client.username}@{client.host}:{client.port}")
    if client.description:
        print(f"说明: {client.description}")

    print("\n正在连接服务器...")
    success, msg = client.connect()
    if not success:
        result = {
            "success": False,
            "message": msg,
            "server": f"{client.username}@{client.host}:{client.port}",
        }
        print(f"[ERROR] 连接失败: {msg}")
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 1

    print("[OK] 连接成功")
    success, msg, stdout, stderr, code = client.exec_command("uname -a")
    system_info = stdout.strip() if success and code == 0 else "获取失败"

    result = {
        "success": True,
        "message": "连接测试成功",
        "server": client.safe_config(),
        "system": system_info,
    }

    print("\n" + "=" * 50)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    client.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
