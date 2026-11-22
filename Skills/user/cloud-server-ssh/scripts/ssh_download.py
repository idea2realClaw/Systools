#!/usr/bin/env python3
"""从远程服务器下载文件或目录到本地。"""

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from ssh_client import SSHClient


def main():
    parser = argparse.ArgumentParser(description="从远程服务器下载文件")
    parser.add_argument("--remote", "-r", required=True, help="远程文件或目录路径")
    parser.add_argument("--local", "-l", required=True, help="本地目标路径")
    parser.add_argument("--json", "-j", action="store_true", help="以 JSON 格式输出")
    args = parser.parse_args()

    remote_path = args.remote.rstrip("/")
    local_path = Path(args.local).expanduser().resolve()

    client = SSHClient()
    print("正在下载...")
    print(f"  远程: {remote_path}")
    print(f"  本地: {local_path}\n")

    success, msg, stdout, stderr, code = client.exec_command(f"test -d '{remote_path}' && echo DIR || echo FILE")
    if success and stdout.strip() == "DIR":
        success, msg = client.download_directory(remote_path, str(local_path))
    else:
        local_path.parent.mkdir(parents=True, exist_ok=True)
        success, msg = client.download_file(remote_path, str(local_path))
    client.close()

    result = {
        "success": success,
        "message": msg,
        "remote": remote_path,
        "local": str(local_path),
    }

    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(f"[{'OK' if success else 'ERROR'}] {msg}")

    return 0 if success else 1


if __name__ == "__main__":
    sys.exit(main())
