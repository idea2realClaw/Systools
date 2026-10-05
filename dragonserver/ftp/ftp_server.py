"""
FTP Server - D:\ClawData\WorkBuddy
使用 pyftpdlib 搭建，支持：
  - 账号访问（读写权限）
  - 匿名访问（只读权限）
  - 被动模式（适合 NAT/防火墙环境）
启动后监听 0.0.0.0:21
"""

import os
import socket
from pyftpdlib.handlers import FTPHandler
from pyftpdlib.servers import FTPServer
from pyftpdlib.authorizers import DummyAuthorizer

# ─────────────── 配置区 ───────────────
FTP_ROOT     = r"D:\Github\dragonserver\ftp\ftproot"   # 共享目录（统一迁移）
FTP_PORT     = 21                          # FTP 端口（标准端口）
PASSIVE_PORT_RANGE = (60000, 60100)        # 被动模式端口范围

# 账号列表：(用户名, 密码, 权限)
# 权限说明：e=改变目录 l=列出 r=下载 a=追加 d=删除 f=重命名 m=创建目录 w=上传 M=chmod
USERS = [
    ("admin", "Admin@1234", "elradfmwMT"),   # 管理员：完整读写权限
    ("viewer", "View@1234", "elr"),           # 只读账号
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

    # 添加账号
    for username, password, perm in USERS:
        authorizer.add_user(username, password, FTP_ROOT, perm=perm)
        print(f"  [用户] {username}  权限={perm}")

    # 匿名访问
    if ANONYMOUS_ENABLED:
        authorizer.add_anonymous(FTP_ROOT, perm=ANONYMOUS_PERM)
        print(f"  [匿名] anonymous  权限={ANONYMOUS_PERM}（只读）")

    # 2. 配置 FTP Handler
    handler = FTPHandler
    handler.authorizer = authorizer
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
    print("    admin   / Admin@1234  （读写）")
    print("    viewer  / View@1234   （只读）")
    if ANONYMOUS_ENABLED:
        print("    anonymous            （匿名只读）")
    print("="*55)
    print("  按 Ctrl+C 停止服务器\n")

    server.serve_forever()


if __name__ == "__main__":
    main()
