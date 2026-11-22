#!/usr/bin/env python3
"""在远程服务器上执行单个命令。"""

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from ssh_client import SSHClient


def main():
    parser = argparse.ArgumentParser(description="在远程服务器上执行命令")
    parser.add_argument("--cmd", "-c", required=True, help="要执行的命令")
    parser.add_argument("--json", "-j", action="store_true", help="以 JSON 格式输出")
    args = parser.parse_args()

    client = SSHClient()
    success, msg, stdout, stderr, code = client.exec_command(args.cmd)
    client.close()

    result = {
        "success": success and code == 0,
        "command": args.cmd,
        "exit_code": code,
        "stdout": stdout,
        "stderr": stderr,
        "message": msg if not success else "执行成功",
    }

    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        if result["success"]:
            print(f"[OK] 命令执行成功 (退出码: {code})")
            if stdout:
                print("\n--- 标准输出 ---")
                print(stdout)
            if stderr:
                print("\n--- 标准错误 ---")
                print(stderr)
        else:
            print(f"[ERROR] 命令执行失败: {msg}")
            if stderr:
                print("\n--- 错误信息 ---")
                print(stderr)

    return 0 if result["success"] else 1


if __name__ == "__main__":
    sys.exit(main())
