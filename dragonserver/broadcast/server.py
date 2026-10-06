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
  - 自带正确 MIME (html/css/js/png/json/webmanifest 等, 并补齐字体 woff2/woff/ttf/otf)
  - 静态资源 no-cache + Last-Modified(可 304 复用), 避免篆体字 20MB 字库每次重复下载
  - 路径穿越防护 (基于 http.server 的安全解析)
  - PID 写入项目根 .tmp/web.pid, 供 stop_all.bat 停止
"""
import os
import sys
from pathlib import Path
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

PROJECT_ROOT = Path(__file__).resolve().parent
# 龙族统一数据根目录：D:\DragonServer（ftp / www / hub）
DRAGON_ROOT = Path(os.environ.get("DRAGON_ROOT") or r"D:\DragonServer")
WEB_ROOT = Path(os.environ.get("WEB_ROOT") or str(DRAGON_ROOT / "www"))
# 临时文件统一放 D:\tmp（师父规定：不要到处乱建临时目录）
TMP_DIR = Path(os.environ.get("DRAGON_TMP") or r"D:\tmp")
TMP_DIR.mkdir(parents=True, exist_ok=True)
PID_FILE = TMP_DIR / "web.pid"

PORT = int(os.environ.get("WEB_PORT", "80"))


# Python 标准库 mimetypes 不认识字体扩展名, 会降级为 application/octet-stream,
# 浏览器可能因此拒绝加载 @font-face 字体 -> 字库加载失败。此处显式补齐。
EXTRA_MIME = {
    ".woff2": "font/woff2",
    ".woff": "font/woff",
    ".ttf": "font/ttf",
    ".otf": "font/otf",
    ".eot": "application/vnd.ms-fontobject",
    ".webmanifest": "application/manifest+json",
}

# 这些是体积较大的静态资源(篆体字字库单文件最大 6.8MB, 全集合计约 20MB)。
# 若一律 no-store, 每次访问都要重新下载 20MB, 页面会长时间卡在"字库加载中"。
# 改为 no-cache: 浏览器每次都来校验, 服务端用 Last-Modified 返回 304,
# 未变更时几乎零流量; 镜像更新后 mtime 变化会自动重新下发。
CACHEABLE_EXTS = {
    ".woff2", ".woff", ".ttf", ".otf", ".eot",
    ".png", ".jpg", ".jpeg", ".gif", ".svg", ".ico",
    ".css", ".js", ".webmanifest",
}


class BroadcastServer(ThreadingHTTPServer):
    # HTTP/1.0 下每个子资源都新建连接, 页面初始化会一次性并发十几个请求,
    # 默认监听 backlog 只有 5, 偏小易在瞬时并发下丢连接(经 Funnel 表现为 502)。
    request_queue_size = 128
    daemon_threads = True


class BroadcastHandler(SimpleHTTPRequestHandler):
    extensions_map = {**SimpleHTTPRequestHandler.extensions_map, **EXTRA_MIME}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(WEB_ROOT), **kwargs)

    def log_message(self, *args):
        # 静默访问日志, 避免刷屏
        pass

    def end_headers(self):
        # HTML/JSON 等小文本: 禁止缓存, 保证镜像更新后立即生效
        # 大体积静态资源: no-cache + Last-Modified(父类已发) => 可 304 复用
        path = self.path.split("?", 1)[0].lower()
        if any(path.endswith(ext) for ext in CACHEABLE_EXTS):
            self.send_header("Cache-Control", "no-cache")
        else:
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
        srv = BroadcastServer(("0.0.0.0", PORT), BroadcastHandler)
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
