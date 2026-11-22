#!/usr/bin/env python3
"""
Cloud Server SSH Client - 安全版核心连接模块
默认在终端输入密码，并在首次连接时确认主机指纹。
"""

import base64
import getpass
import hashlib
import json
import os
import socket
import sys
from pathlib import Path

import paramiko


def format_fingerprint(key):
    return base64.b64encode(hashlib.sha256(key.asbytes()).digest()).decode("ascii").rstrip("=")


def format_known_hosts_host(host, port):
    return host if int(port) == 22 else f"[{host}]:{port}"


class InteractiveHostKeyPolicy(paramiko.MissingHostKeyPolicy):
    """首次连接时在终端确认主机指纹，并写入 known_hosts。"""

    def __init__(self, known_hosts_file, host_alias):
        self.known_hosts_file = Path(known_hosts_file).expanduser()
        self.host_alias = host_alias

    def missing_host_key(self, client, hostname, key):
        from paramiko import SSHException

        fingerprint = format_fingerprint(key)
        print(f"[WARN] 未在 known_hosts 中找到 {self.host_alias} 的主机指纹。")
        print(f"[WARN] 指纹类型: {key.get_name()}")
        print(f"[WARN] SHA256:{fingerprint}")
        answer = input("是否信任该主机并写入 known_hosts? [y/N]: ").strip().lower()
        if answer not in {"y", "yes"}:
            raise SSHException("用户拒绝信任未知主机指纹")

        self.known_hosts_file.parent.mkdir(parents=True, exist_ok=True)
        client.get_host_keys().add(self.host_alias, key.get_name(), key)
        client.save_host_keys(str(self.known_hosts_file))
        print(f"[INFO] 已保存主机指纹到 {self.known_hosts_file}")


class SaveHostKeyPolicy(paramiko.MissingHostKeyPolicy):
    """自动保存当前主机指纹到 known_hosts。"""

    def __init__(self, known_hosts_file, host_alias):
        self.known_hosts_file = Path(known_hosts_file).expanduser()
        self.host_alias = host_alias

    def missing_host_key(self, client, hostname, key):
        self.known_hosts_file.parent.mkdir(parents=True, exist_ok=True)
        client.get_host_keys().add(self.host_alias, key.get_name(), key)
        client.save_host_keys(str(self.known_hosts_file))


class SSHClient:
    def __init__(self, config_path=None, host_key_policy="interactive"):
        if config_path is None:
            config_path = Path(__file__).parent.parent / "Config.json"

        self.config_path = Path(config_path).expanduser().resolve()
        with open(self.config_path, "r", encoding="utf-8") as f:
            self.config = json.load(f)

        missing = [key for key in ("host", "port", "username") if not self.config.get(key)]
        if missing:
            raise ValueError(f"配置文件缺少字段: {', '.join(missing)}")

        self.host = str(self.config["host"])
        self.port = int(self.config["port"])
        self.username = str(self.config["username"])
        self.description = self.config.get("description", "")
        self.client = None
        self.host_key_policy = host_key_policy
        self.known_hosts_file = Path.home() / ".ssh" / "known_hosts"

    def safe_config(self):
        return {
            "host": self.host,
            "port": self.port,
            "username": self.username,
            "description": self.description,
        }

    def known_hosts_host(self):
        return format_known_hosts_host(self.host, self.port)

    def _load_known_hosts(self, client):
        client.load_system_host_keys()
        if self.known_hosts_file.exists():
            try:
                client.load_host_keys(str(self.known_hosts_file))
            except Exception:
                pass

    def _build_client(self):
        client = paramiko.SSHClient()
        self._load_known_hosts(client)

        if self.host_key_policy == "interactive":
            policy = InteractiveHostKeyPolicy(self.known_hosts_file, self.known_hosts_host())
        elif self.host_key_policy == "reject":
            policy = paramiko.RejectPolicy()
        elif self.host_key_policy == "accept":
            policy = SaveHostKeyPolicy(self.known_hosts_file, self.known_hosts_host())
        else:
            raise ValueError(f"不支持的 host_key_policy: {self.host_key_policy}")

        client.set_missing_host_key_policy(policy)
        return client

    def _prompt_password(self):
        prompt = f"请输入 {self.username}@{self.host} 的 SSH 密码: "
        try:
            return getpass.getpass(prompt)
        except EOFError:
            print(prompt, end="", flush=True)
            return sys.stdin.readline().rstrip("\n")

    def _remote_server_key(self, timeout=10):
        sock = None
        transport = None
        try:
            sock = socket.create_connection((self.host, self.port), timeout=timeout)
            transport = paramiko.Transport(sock)
            transport.banner_timeout = timeout
            transport.start_client(timeout=timeout)
            return transport.get_remote_server_key()
        finally:
            if transport is not None:
                transport.close()
            if sock is not None:
                sock.close()

    def is_host_key_trusted(self, key):
        host_keys = paramiko.HostKeys()
        if self.known_hosts_file.exists():
            try:
                host_keys.load(str(self.known_hosts_file))
            except Exception:
                return False

        entry = host_keys.get(self.known_hosts_host())
        if not entry:
            return False
        known_key = entry.get(key.get_name())
        return bool(known_key and known_key == key)

    def fetch_host_key_info(self, timeout=10):
        key = self._remote_server_key(timeout=timeout)
        return {
            "host": self.host,
            "port": self.port,
            "known_hosts_host": self.known_hosts_host(),
            "key_type": key.get_name(),
            "fingerprint_sha256": format_fingerprint(key),
            "trusted": self.is_host_key_trusted(key),
        }

    def trust_current_host_key(self, timeout=10):
        key = self._remote_server_key(timeout=timeout)
        host_keys = paramiko.HostKeys()
        if self.known_hosts_file.exists():
            try:
                host_keys.load(str(self.known_hosts_file))
            except Exception:
                pass

        self.known_hosts_file.parent.mkdir(parents=True, exist_ok=True)
        host_keys.add(self.known_hosts_host(), key.get_name(), key)
        host_keys.save(str(self.known_hosts_file))
        return self.fetch_host_key_info(timeout=timeout)

    def connect(self, password=None):
        """建立 SSH 连接。默认在终端安全输入密码。"""
        self.client = self._build_client()
        if password is None:
            password = os.environ.get("SSH_PASSWORD")
        if password is None:
            password = self._prompt_password()
        if not password:
            return False, "未输入密码，已取消连接"

        try:
            self.client.connect(
                hostname=self.host,
                port=self.port,
                username=self.username,
                password=password,
                timeout=30,
                banner_timeout=30,
                auth_timeout=30,
                look_for_keys=False,
                allow_agent=False,
            )
            return True, "连接成功"
        except paramiko.AuthenticationException:
            return False, "认证失败，请检查密码是否正确"
        except paramiko.BadHostKeyException as e:
            return False, f"主机指纹校验失败: {e}"
        except paramiko.SSHException as e:
            return False, f"SSH 连接错误: {e}"
        except Exception as e:
            return False, f"连接失败: {e}"

    def exec_command(self, command, timeout=120):
        if not self.client:
            success, msg = self.connect()
            if not success:
                return success, msg, "", "", -1

        try:
            stdin, stdout, stderr = self.client.exec_command(command, timeout=timeout)
            stdout_data = stdout.read().decode("utf-8", errors="ignore")
            stderr_data = stderr.read().decode("utf-8", errors="ignore")
            exit_code = stdout.channel.recv_exit_status()
            return True, "执行成功", stdout_data, stderr_data, exit_code
        except Exception as e:
            return False, f"命令执行失败: {e}", "", "", -1

    def upload_file(self, local_path, remote_path):
        if not self.client:
            success, msg = self.connect()
            if not success:
                return success, msg

        try:
            sftp = self.client.open_sftp()
            remote_dir = str(Path(remote_path).parent).replace("\\", "/")
            self._ensure_remote_dir(sftp, remote_dir)
            sftp.put(local_path, remote_path)
            sftp.close()
            return True, f"上传成功: {local_path} -> {remote_path}"
        except Exception as e:
            return False, f"上传失败: {e}"

    def upload_directory(self, local_dir, remote_dir):
        if not self.client:
            success, msg = self.connect()
            if not success:
                return success, msg

        try:
            sftp = self.client.open_sftp()
            self._ensure_remote_dir(sftp, remote_dir)

            local_path = Path(local_dir)
            uploaded = 0
            failed = []

            for item in local_path.rglob("*"):
                if item.is_file():
                    rel_path = item.relative_to(local_path).as_posix()
                    remote_file = f"{remote_dir.rstrip('/')}/{rel_path}"
                    remote_file_dir = str(Path(remote_file).parent).replace("\\", "/")
                    self._ensure_remote_dir(sftp, remote_file_dir)
                    try:
                        sftp.put(str(item), remote_file)
                        uploaded += 1
                        print(f"[UPLOAD] {rel_path}")
                    except Exception as e:
                        failed.append((rel_path, str(e)))

            sftp.close()
            if failed:
                return True, f"上传完成: {uploaded} 个文件成功, {len(failed)} 个失败"
            return True, f"上传完成: {uploaded} 个文件"
        except Exception as e:
            return False, f"目录上传失败: {e}"

    def download_file(self, remote_path, local_path):
        if not self.client:
            success, msg = self.connect()
            if not success:
                return success, msg

        try:
            sftp = self.client.open_sftp()
            Path(local_path).parent.mkdir(parents=True, exist_ok=True)
            sftp.get(remote_path, local_path)
            sftp.close()
            return True, f"下载成功: {remote_path} -> {local_path}"
        except Exception as e:
            return False, f"下载失败: {e}"

    def download_directory(self, remote_dir, local_dir):
        if not self.client:
            success, msg = self.connect()
            if not success:
                return success, msg

        try:
            sftp = self.client.open_sftp()
            Path(local_dir).mkdir(parents=True, exist_ok=True)

            downloaded = 0
            failed = []

            def download_recursive(remote_path, local_path):
                nonlocal downloaded, failed
                try:
                    items = sftp.listdir_attr(remote_path)
                except IOError:
                    try:
                        Path(local_path).parent.mkdir(parents=True, exist_ok=True)
                        sftp.get(remote_path, local_path)
                        downloaded += 1
                        print(f"[DOWNLOAD] {remote_path}")
                    except Exception as e:
                        failed.append((remote_path, str(e)))
                    return

                Path(local_path).mkdir(parents=True, exist_ok=True)
                for item in items:
                    remote_item = f"{remote_path.rstrip('/')}/{item.filename}"
                    local_item = str(Path(local_path) / item.filename)
                    if item.st_mode and (item.st_mode & 0o40000):
                        download_recursive(remote_item, local_item)
                    else:
                        try:
                            sftp.get(remote_item, local_item)
                            downloaded += 1
                            print(f"[DOWNLOAD] {remote_item}")
                        except Exception as e:
                            failed.append((remote_item, str(e)))

            download_recursive(remote_dir, local_dir)
            sftp.close()
            if failed:
                return True, f"下载完成: {downloaded} 个文件成功, {len(failed)} 个失败"
            return True, f"下载完成: {downloaded} 个文件"
        except Exception as e:
            return False, f"目录下载失败: {e}"

    def _ensure_remote_dir(self, sftp, remote_dir):
        remote_dir = remote_dir.replace("\\", "/")
        dirs = []
        while remote_dir and remote_dir != "/":
            try:
                sftp.stat(remote_dir)
                break
            except IOError:
                dirs.append(remote_dir)
                remote_dir = str(Path(remote_dir).parent).replace("\\", "/")

        for directory in reversed(dirs):
            try:
                sftp.mkdir(directory)
            except IOError:
                pass

    def close(self):
        if self.client:
            self.client.close()
            self.client = None


def get_client():
    return SSHClient()


if __name__ == "__main__":
    print("Cloud Server SSH Client - 安全版核心模块")
    print("此模块供其他脚本调用，不建议直接运行")
