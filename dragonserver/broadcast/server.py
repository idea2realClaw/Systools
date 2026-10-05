#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
龙族广播信息网站 - 缺省静态 Web 服务器 (默认端口 80, 仅标准库, 无第三方依赖)

作用:
  把 www.idea2real.cn 的完整离线镜像 (本目录 site/) 作为龙竹节点的"缺省网站"对外提供。
  镜像内容由龙竹定期从 www.idea2real.cn 拉取并更新 (见 broadcast/README.md)。

端口:
  默认 80 (HTTP 缺省端口)。可用环境变量 WEB_PORT 覆盖, 例如 WEB_PORT=8081。
  绑定 80 需要管理员权限; 若权限不足会给出明确提示。

特性:
  - 纯标准库, 跨平台 (Windows / macOS / Linux)
  - 自动处理目录首页 (/ 与 /zhuantizi/ 均回退到 index.html)
  - 自带正确 MIME (html/css/js/png/json/webmanifest 等)
  - 路径穿越防护 (基于 http.server 的安全解析)
  - PID 写入项目根 .tmp/web.pid, 供 stop_all.bat 停止
"""
import os
import sys
from pathlib import Path
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

PROJECT_ROOT = Path(__file__).resolve().parent
WEB_ROOT = PROJECT_ROOT / "site"
TMP_DIR = PROJECT_ROOT.parent / ".tmp"
TMP_DIR.mkdir(parents=True, exist_ok=True)
PID_FILE = TMP_DIR / "web.pid"

PORT = int(os.environ.get("WEB_PORT", "80"))


class BroadcastHandler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(WEB_ROOT), **kwargs)

    def log_message(self, *args):
        # 静默访问日志, 避免刷屏
        pass

    def end_headers(self):
        # 禁止缓存镜像内容, 方便更新后立即生效
        self.send_header("Cache-Control", "no-store")
        super().end_headers()


def write_pid():
    try:
        PID_FILE.write_text(str(os.getpid()))
    except Exception:
        pass


def main():
    write_pid()
    try:
        srv = ThreadingHTTPServer(("0.0.0.0", PORT), BroadcastHandler)
    except OSError as e:
        sys.stderr.write(
            f"\n❌ 无法绑定端口 {PORT}: {e}\n"
            f"   若使用缺省 80 端口, 请【以管理员身份运行】启动脚本, \n"
            f"   或设置环境变量 WEB_PORT 改用其它端口 (例如 8081)。\n"
        )
        if PID_FILE.exists():
            try:
                PID_FILE.unlink()
            except Exception:
                pass
        sys.exit(1)

    print("=" * 50)
    print("🐉 龙族广播信息网站 (缺省 Web 服务) 已启动")
    print(f"🌐 本机访问:  http://localhost:{PORT}/")
    print(f"🌐 局域网:    http://<本机IP>:{PORT}/")
    print(f"📁 网站根目录: {WEB_ROOT}")
    print("=" * 50)
    try:
        srv.serve_forever()
    finally:
        if PID_FILE.exists():
            try:
                PID_FILE.unlink()
            except Exception:
                pass


if __name__ == "__main__":
    main()
