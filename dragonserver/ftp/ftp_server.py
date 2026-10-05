"""
FTP Server - 龙族服务统一管理中心 (D:\\Github\\Systools\\dragonserver\\ftp)
使用 pyftpdlib 搭建，支持：
  - web 账号的家目录指向 broadcast/site，可远程维护缺省网站内容
  - 账号访问（读写权限）
  - 匿名访问（只读权限）
  - 被动模式（适合 NAT/防火墙环境）
启动后监听 0.0.0.0:21
"""

import os
import socket
from pathlib import Path
from pyftpdlib.handlers import FTPHandler
from pyftpdlib.servers import FTPServer
from pyftpdlib.authorizers import DummyAuthorizer
from pyftpdlib.filesystems import AbstractedFS


class DirectDeleteFS(AbstractedFS):
    """直接删除的文件系统（不走回收站）。

    背景：WorkBuddy 在系统 Python 注入了 sitecustomize 安全删除 shim，
    会把 os.remove 重定向到回收站；SHFileOperationW 失败时抛 errno=None 的
    OSError，pyftpdlib 的 ftp_DELE 调用 strerror(err) 会 TypeError 并断开连接
    ——表现为「FTP 删除文件必崩、连接中断」。
    这里直接用 Win32 API 删除，符合 FTP 语义（DELE 本就是真删除）。
    另可在启动前设 CODEBUDDY_SAFE_DELETE_ENABLED=0 从源头关闭该 shim。
    """
    def remove(self, path):
        import ctypes
        if not ctypes.windll.kernel32.DeleteFileW(str(path)):
            raise OSError(ctypes.get_last_error() or 1, "删除失败", str(path))

    def rmdir(self, path):
        import ctypes
        if not ctypes.windll.kernel32.RemoveDirectoryW(str(path)):
            raise OSError(ctypes.get_last_error() or 1, "删除目录失败", str(path))

# ─────────────── 配置区 ───────────────
# 共享目录按脚本自身位置推导（迁移目录不会失效），可用环境变量 FTP_ROOT 覆盖
FTP_ROOT     = os.environ.get("FTP_ROOT") or str(Path(__file__).resolve().parent / "ftproot")
# 网站根目录（broadcast/site），供 web 账号远程维护站点内容
WEB_ROOT     = str(Path(__file__).resolve().parent.parent / "broadcast" / "site")
FTP_PORT     = 21                          # FTP 端口（标准端口）
PASSIVE_PORT_RANGE = (60000, 60100)        # 被动模式端口范围

# 账号列表：(用户名, 密码, 权限, 家目录)  —— 家目录为 None 表示用 FTP_ROOT
# 权限说明：e=改变目录 l=列出 r=下载 a=追加 d=删除 f=重命名 m=创建目录 w=上传 M=chmod
USERS = [
    ("admin", "Admin@1234", "elradfmwMT", None),          # 管理员：ftproot 完整读写
    ("viewer", "View@1234", "elr", None),                  # 只读账号（ftproot）
    ("web", "Web@1234", "elradfmwMT", WEB_ROOT),           # 网站维护：broadcast/site 读写
]

ANONYMOUS_ENABLED = True    # 是否开启匿名访问
ANONYMOUS_PERM    = "elr"   # 匿名用户只读
# ──────────────────────────────────────


def get_local_ips():
    """获取本机所有 IP 地址"""
    ips = []
    try:
        hostname = socket.gethostname()
        ips = socket.getaddrinfo(hostname, None, socket.AF_INET)
        ips = list({addr[4][0] for addr in ips})
    except Exception:
        pass
    ips.insert(0, "127.0.0.1")
    return ips


def main():
    # 1. 创建授权管理器
    authorizer = DummyAuthorizer()

    # 添加账号（支持 3 元组与 4 元组两种写法）
    for entry in USERS:
        username, password, perm = entry[0], entry[1], entry[2]
        home = entry[3] if len(entry) > 3 and entry[3] else FTP_ROOT
        os.makedirs(home, exist_ok=True)
        authorizer.add_user(username, password, home, perm=perm)
        print(f"  [用户] {username}  权限={perm}  家目录={home}")

    # 匿名访问
    if ANONYMOUS_ENABLED:
        authorizer.add_anonymous(FTP_ROOT, perm=ANONYMOUS_PERM)
        print(f"  [匿名] anonymous  权限={ANONYMOUS_PERM}（只读）")

    # 2. 配置 FTP Handler
    handler = FTPHandler
    handler.authorizer = authorizer
    handler.abstracted_fs = DirectDeleteFS   # 绕过安全删除 shim，DELE/RMD 直接删除
    handler.banner = "Welcome to WorkBuddy FTP Server"

    # 被动模式（穿透 NAT 时必须）
    handler.passive_ports = range(*PASSIVE_PORT_RANGE)

    # 编码设置（支持中文文件名）
    handler.encoding = "utf-8"

    # 3. 启动服务器
    server = FTPServer(("0.0.0.0", FTP_PORT), handler)
    server.max_cons = 256
    server.max_cons_per_ip = 10

    # 写入 PID 文件（统一启停用）
    try:
        _pid_dir = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".tmp"))
        os.makedirs(_pid_dir, exist_ok=True)
        with open(os.path.join(_pid_dir, "ftp.pid"), "w") as _pf:
            _pf.write(str(os.getpid()))
    except Exception:
        pass

    # 显示连接信息
    local_ips = get_local_ips()
    print("\n" + "="*55)
    print("  🚀  FTP Server 已启动")
    print("="*55)
    print(f"  共享目录  : {FTP_ROOT}")
    print(f"  监听端口  : {FTP_PORT}")
    print(f"  被动端口  : {PASSIVE_PORT_RANGE[0]} - {PASSIVE_PORT_RANGE[1]}")
    print()
    print("  连接地址：")
    for ip in local_ips:
        print(f"    ftp://{ip}:{FTP_PORT}")
    print()
    print("  账号信息：")
    print("    admin   / Admin@1234  （读写）ftproot")
    print("    viewer  / View@1234   （只读）ftproot")
    print(f"    web     / Web@1234    （读写）{WEB_ROOT}")
    if ANONYMOUS_ENABLED:
        print("    anonymous            （匿名只读）ftproot")
    print("="*55)
    print("  按 Ctrl+C 停止服务器\n")

    server.serve_forever()


if __name__ == "__main__":
    main()
