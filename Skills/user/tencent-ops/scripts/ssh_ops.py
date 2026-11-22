#!/usr/bin/env python3
"""
tencent-ops SSH 运维脚本
用法：python ssh_ops.py --server <server_alias> --cmd "<command>"
      python ssh_ops.py --server <server_alias> --upload <local_file> <remote_path>
      python ssh_ops.py --server <server_alias> --download <remote_path> <local_file>
      python ssh_ops.py --list

凭据文件（独立存储）：~/.workbuddy/skills/tencent-ops/credentials.json
服务器配置（公开）：~/.workbuddy/skills/tencent-ops/references/servers.json
"""

import argparse
import json
import os
import sys
from pathlib import Path

SKILL_DIR = Path(__file__).parent.parent
SERVERS_FILE = SKILL_DIR / "references" / "servers.json"
CREDENTIALS_FILE = SKILL_DIR / "credentials.json"


def load_servers():
    if not SERVERS_FILE.exists():
        print(f"[ERROR] 服务器配置文件不存在: {SERVERS_FILE}")
        print("请先创建 references/servers.json，参考 references/servers.example.json")
        sys.exit(1)
    with open(SERVERS_FILE, "r", encoding="utf-8") as f:
        return json.load(f)


def load_credentials():
    if not CREDENTIALS_FILE.exists():
        print(f"[ERROR] 凭据文件不存在: {CREDENTIALS_FILE}")
        print("请先创建凭据文件（不会被纳入版本控制）：")
        print(f"  {CREDENTIALS_FILE}")
        print("\n格式示例：")
        example = {
            "lhins-a460yp6q": {
                "password": "你的服务器密码"
            }
        }
        print(json.dumps(example, ensure_ascii=False, indent=2))
        sys.exit(1)
    with open(CREDENTIALS_FILE, "r", encoding="utf-8") as f:
        return json.load(f)


def get_server_config(alias):
    servers = load_servers()
    if alias not in servers:
        print(f"[ERROR] 未找到服务器: {alias}")
        print(f"可用的服务器别名: {list(servers.keys())}")
        sys.exit(1)
    return servers[alias]


def get_ssh_client(server_cfg, creds):
    try:
        import paramiko
    except ImportError:
        print("[ERROR] 需要安装 paramiko：pip install paramiko")
        sys.exit(1)

    instance_id = server_cfg.get("instance_id", "")
    host = server_cfg["host"]
    port = server_cfg.get("port", 22)
    username = server_cfg.get("username", "root")

    # 优先使用密钥文件
    key_file = server_cfg.get("key_file")
    password = None

    if instance_id and instance_id in creds:
        cred = creds[instance_id]
        key_file = cred.get("key_file", key_file)
        password = cred.get("password")
    elif host in creds:
        cred = creds[host]
        key_file = cred.get("key_file", key_file)
        password = cred.get("password")

    client = paramiko.SSHClient()
    client.set_missing_host_key_policy(paramiko.AutoAddPolicy())

    try:
        if key_file:
            key_path = Path(key_file).expanduser()
            print(f"[INFO] 使用密钥连接: {host}:{port} ({username})")
            client.connect(host, port=port, username=username, key_filename=str(key_path), timeout=15)
        elif password:
            print(f"[INFO] 使用密码连接: {host}:{port} ({username})")
            client.connect(host, port=port, username=username, password=password, timeout=15)
        else:
            print(f"[ERROR] 服务器 {host} 没有配置凭据（密码或密钥）")
            sys.exit(1)
    except Exception as e:
        print(f"[ERROR] SSH 连接失败: {e}")
        sys.exit(1)

    return client


def run_command(alias, command, print_output=True):
    """执行远程命令，返回 (stdout, stderr, exit_code)"""
    servers = load_servers()
    creds = load_credentials()
    server_cfg = get_server_config(alias)
    client = get_ssh_client(server_cfg, creds)

    print(f"[RUN] 执行: {command}")
    stdin, stdout, stderr = client.exec_command(command, get_pty=True)
    exit_code = stdout.channel.recv_exit_status()
    out = stdout.read().decode("utf-8", errors="replace")
    err = stderr.read().decode("utf-8", errors="replace")
    client.close()

    if print_output:
        if out:
            print(out)
        if err:
            print(f"[stderr]\n{err}", file=sys.stderr)

    return out, err, exit_code


def upload_file(alias, local_path, remote_path):
    """上传本地文件到远程服务器"""
    servers = load_servers()
    creds = load_credentials()
    server_cfg = get_server_config(alias)
    client = get_ssh_client(server_cfg, creds)

    local = Path(local_path)
    if not local.exists():
        print(f"[ERROR] 本地文件不存在: {local_path}")
        client.close()
        sys.exit(1)

    try:
        import paramiko
        sftp = client.open_sftp()
        print(f"[UPLOAD] 上传: {local_path} -> {remote_path}")
        sftp.put(str(local), remote_path)
        sftp.close()
        print(f"[OK] 上传成功")
    except Exception as e:
        print(f"[ERROR] 上传失败: {e}")
        sys.exit(1)
    finally:
        client.close()


def download_file(alias, remote_path, local_path):
    """从远程服务器下载文件"""
    servers = load_servers()
    creds = load_credentials()
    server_cfg = get_server_config(alias)
    client = get_ssh_client(server_cfg, creds)

    try:
        sftp = client.open_sftp()
        print(f"[DOWNLOAD] 下载: {remote_path} -> {local_path}")
        sftp.get(remote_path, local_path)
        sftp.close()
        print(f"[OK] 下载成功")
    except Exception as e:
        print(f"[ERROR] 下载失败: {e}")
        sys.exit(1)
    finally:
        client.close()


def list_servers():
    servers = load_servers()
    print("[INFO] 已配置的服务器：\n")
    for alias, cfg in servers.items():
        print(f"  [{alias}]")
        print(f"    主机: {cfg['host']}")
        print(f"    端口: {cfg.get('port', 22)}")
        print(f"    用户: {cfg.get('username', 'root')}")
        print(f"    描述: {cfg.get('description', '-')}")
        print(f"    实例ID: {cfg.get('instance_id', '-')}")
        print()


def main():
    parser = argparse.ArgumentParser(description="腾讯云服务器 SSH 运维工具")
    parser.add_argument("--server", "-s", help="服务器别名（在 servers.json 中定义）")
    parser.add_argument("--cmd", "-c", help="要执行的远程命令")
    parser.add_argument("--upload", "-u", nargs=2, metavar=("LOCAL", "REMOTE"), help="上传文件")
    parser.add_argument("--download", "-d", nargs=2, metavar=("REMOTE", "LOCAL"), help="下载文件")
    parser.add_argument("--list", "-l", action="store_true", help="列出所有服务器")
    parser.add_argument("--install-deps", action="store_true", help="安装依赖（paramiko）")

    args = parser.parse_args()

    if args.install_deps:
        import subprocess
        subprocess.run([sys.executable, "-m", "pip", "install", "paramiko"], check=True)
        print("[OK] 依赖安装完成")
        return

    if args.list:
        list_servers()
        return

    if not args.server:
        parser.print_help()
        sys.exit(1)

    if args.cmd:
        run_command(args.server, args.cmd)
    elif args.upload:
        upload_file(args.server, args.upload[0], args.upload[1])
    elif args.download:
        download_file(args.server, args.download[0], args.download[1])
    else:
        print("[ERROR] 请指定操作：--cmd、--upload 或 --download")
        parser.print_help()
        sys.exit(1)


if __name__ == "__main__":
    main()

