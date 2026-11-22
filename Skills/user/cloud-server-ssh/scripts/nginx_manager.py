#!/usr/bin/env python3
"""管理远程服务器上的 Nginx。"""

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from ssh_client import SSHClient


ACTION_MAP = {
    "status": "systemctl status nginx --no-pager",
    "start": "systemctl start nginx",
    "stop": "systemctl stop nginx",
    "restart": "systemctl restart nginx",
    "reload": "systemctl reload nginx",
    "test": "nginx -t",
    "version": "nginx -v 2>&1",
}


def main():
    parser = argparse.ArgumentParser(description="管理远程服务器上的 Nginx")
    parser.add_argument("--action", "-a", required=True, choices=sorted(ACTION_MAP.keys()), help="要执行的操作")
    parser.add_argument("--json", "-j", action="store_true", help="以 JSON 格式输出")
    args = parser.parse_args()

    client = SSHClient()
    success, msg, stdout, stderr, code = client.exec_command(ACTION_MAP[args.action])
    client.close()

    result = {
        "success": success and code == 0,
        "action": args.action,
        "exit_code": code,
        "stdout": stdout,
        "stderr": stderr,
        "message": msg,
    }

    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(f"[{'OK' if result['success'] else 'ERROR'}] Nginx {args.action}")
        if stdout:
            print("\n--- 输出 ---")
            print(stdout)
        if stderr:
            print("\n--- 错误 ---")
            print(stderr)

    return 0 if result["success"] else 1


if __name__ == "__main__":
    sys.exit(main())
