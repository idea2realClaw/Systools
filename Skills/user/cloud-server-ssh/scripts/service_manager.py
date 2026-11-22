#!/usr/bin/env python3
"""管理远程服务器上的 systemd 服务。"""

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from ssh_client import SSHClient


ACTIONS = {
    "status": "systemctl status {service} --no-pager",
    "start": "systemctl start {service}",
    "stop": "systemctl stop {service}",
    "restart": "systemctl restart {service}",
    "enable": "systemctl enable {service}",
    "disable": "systemctl disable {service}",
    "logs": "journalctl -u {service} --no-pager -n 50",
    "logs-full": "journalctl -u {service} --no-pager",
}


def main():
    parser = argparse.ArgumentParser(description="管理远程服务器上的 systemd 服务")
    parser.add_argument("--service", "-s", required=True, help="服务名称")
    parser.add_argument("--action", "-a", required=True, choices=sorted(ACTIONS.keys()), help="要执行的操作")
    parser.add_argument("--json", "-j", action="store_true", help="以 JSON 格式输出")
    args = parser.parse_args()

    command = ACTIONS[args.action].format(service=args.service)
    client = SSHClient()
    success, msg, stdout, stderr, code = client.exec_command(command)
    client.close()

    result = {
        "success": success and code == 0,
        "service": args.service,
        "action": args.action,
        "exit_code": code,
        "stdout": stdout,
        "stderr": stderr,
        "message": msg,
    }

    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(f"[{'OK' if result['success'] else 'ERROR'}] {args.service} {args.action}")
        if stdout:
            print("\n--- 输出 ---")
            print(stdout)
        if stderr:
            print("\n--- 错误 ---")
            print(stderr)

    return 0 if result["success"] else 1


if __name__ == "__main__":
    sys.exit(main())
