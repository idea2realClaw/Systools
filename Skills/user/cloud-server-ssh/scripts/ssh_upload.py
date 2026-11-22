#!/usr/bin/env python3
"""上传本地文件或目录到远程服务器。"""

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from ssh_client import SSHClient


def main():
    parser = argparse.ArgumentParser(description="上传文件到远程服务器")
    parser.add_argument("--local", "-l", required=True, help="本地文件或目录路径")
    parser.add_argument("--remote", "-r", required=True, help="远程目标路径")
    parser.add_argument("--json", "-j", action="store_true", help="以 JSON 格式输出")
    args = parser.parse_args()

    local_path = Path(args.local).expanduser().resolve()
    remote_path = args.remote.rstrip("/")
    if not local_path.exists():
        result = {"success": False, "message": f"本地路径不存在: {local_path}"}
        print(json.dumps(result, ensure_ascii=False, indent=2) if args.json else f"[ERROR] {result['message']}")
        return 1

    client = SSHClient()
    print("正在上传...")
    print(f"  本地: {local_path}")
    print(f"  远程: {remote_path}\n")

    if local_path.is_file():
        success, msg = client.upload_file(str(local_path), remote_path)
    else:
        success, msg = client.upload_directory(str(local_path), remote_path)
    client.close()

    result = {
        "success": success,
        "message": msg,
        "local": str(local_path),
        "remote": remote_path,
    }

    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(f"[{'OK' if success else 'ERROR'}] {msg}")

    return 0 if success else 1


if __name__ == "__main__":
    sys.exit(main())
