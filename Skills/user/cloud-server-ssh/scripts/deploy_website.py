#!/usr/bin/env python3
"""部署静态网站到远程服务器目录。"""

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from ssh_client import SSHClient


def main():
    parser = argparse.ArgumentParser(description="部署静态网站到远程服务器")
    parser.add_argument("--local", "-l", required=True, help="本地网站目录或文件")
    parser.add_argument("--remote", "-r", required=True, help="远程网站目录")
    parser.add_argument("--owner", help="可选，部署后设置属主，例如 www:www")
    parser.add_argument("--json", "-j", action="store_true", help="以 JSON 格式输出")
    args = parser.parse_args()

    local_path = Path(args.local).expanduser().resolve()
    remote_path = args.remote.rstrip("/")
    if not local_path.exists():
        result = {"success": False, "message": f"本地路径不存在: {local_path}"}
        print(json.dumps(result, ensure_ascii=False, indent=2) if args.json else f"[ERROR] {result['message']}")
        return 1

    client = SSHClient()
    print("=" * 50)
    print("静态网站部署")
    print("=" * 50)
    print(f"本地路径: {local_path}")
    print(f"远程目录: {remote_path}\n")

    success, msg, stdout, stderr, code = client.exec_command(f"mkdir -p '{remote_path}'")
    if not success or code != 0:
        client.close()
        result = {"success": False, "message": f"创建远程目录失败: {stderr or msg}"}
        print(json.dumps(result, ensure_ascii=False, indent=2) if args.json else f"[ERROR] {result['message']}")
        return 1

    if local_path.is_file():
        success, msg = client.upload_file(str(local_path), f"{remote_path}/{local_path.name}")
    else:
        success, msg = client.upload_directory(str(local_path), remote_path)
    if not success:
        client.close()
        result = {"success": False, "message": msg}
        print(json.dumps(result, ensure_ascii=False, indent=2) if args.json else f"[ERROR] {msg}")
        return 1

    client.exec_command(f"chmod -R 755 '{remote_path}'")
    if args.owner:
        client.exec_command(f"chown -R {args.owner} '{remote_path}'")
    _, _, verify_out, verify_err, verify_code = client.exec_command(f"find '{remote_path}' -maxdepth 2 | head -20")
    client.close()

    result = {
        "success": True,
        "message": msg,
        "local": str(local_path),
        "remote": remote_path,
        "verify": verify_out if verify_code == 0 else verify_err,
    }

    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(f"[OK] {msg}")
        print("\n--- 远程目录预览 ---")
        print(result["verify"])

    return 0


if __name__ == "__main__":
    sys.exit(main())
