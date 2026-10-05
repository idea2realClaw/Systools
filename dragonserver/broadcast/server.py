#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
龙族广播信息网站 · 缺省 Web 服务器（端口 80，纯标准库）

把 `www.idea2real.cn` 的静态镜像（位于本目录 `site/`）作为龙族服务的
「缺省网站」对外提供，可作为 dragonserver 的统一入口落地页。

特性：
  - 默认监听 80（HTTP 缺省端口）；可用环境变量 WEB_PORT 覆盖
  - 无管理员权限导致 80 绑定失败时，自动回退到 8088 并打印提示
  - 仅标准库，零依赖
  - 目录请求自动定位 index.html；路径穿越防护
  - 进程号写入 .tmp/web.pid，实际监听端口写入 .tmp/web.port
    （供 stop_all.bat 与 WebUI 监控读取）

启动：
  python broadcast/server.py            # 监听 80（需管理员）
  WEB_PORT=8088 python broadcast/server.py
"""
import os
import sys
import json
import mimetypes
import threading
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

# ============ 配置 ============
PROJECT_ROOT = Path(__file__).resolve().parent.parent   # .../dragonserver
SITE_DIR = Path(__file__).resolve().parent / "site"      # .../dragonserver/broadcast/site
TMP_DIR = PROJECT_ROOT / ".tmp"
TMP_DIR.mkdir(parents=True, exist_ok=True)

PID_FILE = TMP_DIR / "web.pid"
PORT_FILE = TMP_DIR / "web.port"

# 缺省端口 80；可用环境变量覆盖（非管理员环境可设为 8088 等）
DEFAULT_PORT = int(os.environ.get("WEB_PORT", "80"))
FALLBACK_PORT = 8088

# 显式覆盖部分 MIME，保证中文与脚本正确解析
MIME_OVERRIDE = {
    ".js": "text/javascript; charset=utf-8",
    ".mjs": "text/javascript; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".html": "text/html; charset=utf-8",
    ".json": "application/json; charset=utf-8",
    ".svg": "image/svg+xml",
    ".ico": "image/x-icon",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".gif": "image/gif",
    ".woff": "font/woff",
    ".woff2": "font/woff2",
    ".txt": "text/plain; charset=utf-8",
}


def write_pid():
    try:
        PID_FILE.write_text(str(os.getpid()))
    except Exception:
        pass


def write_port(port):
    try:
        PORT_FILE.write_text(str(port))
    except Exception:
        pass


def guess_type(path: Path) -> str:
    ext = path.suffix.lower()
    if ext in MIME_OVERRIDE:
        return MIME_OVERRIDE[ext]
    guessed, _ = mimetypes.guess_type(str(path))
    if guessed:
        return guessed
    return "application/octet-stream"


def resolve_safe(rel_path: str) -> Path:
    """把请求路径安全地映射到 SITE_DIR 内的真实文件，禁止穿越。"""
    # 去掉查询串与锚点，规范化
    rel = rel_path.split("?", 1)[0].split("#", 1)[0]
    if rel.startswith("/"):
        rel = rel[1:]
    # 反目录穿越：用纯字符串处理，再 resolve 校验
    candidate = (SITE_DIR / rel).resolve()
    try:
        candidate.relative_to(SITE_DIR.resolve())
    except ValueError:
        return None
    # 目录 → index.html
    if candidate.is_dir():
        idx = candidate / "index.html"
        return idx if idx.is_file() else None
    if candidate.is_file():
        return candidate
    return None


class Handler(BaseHTTPRequestHandler):
    server_version = "DragonWeb/1.0"

    def _send(self, fpath: Path, code=200):
        ctype = guess_type(fpath)
        try:
            with open(fpath, "rb") as f:
                data = f.read()
        except Exception:
            self.send_error(404)
            return
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path in ("/", "/index.html"):
            target = SITE_DIR / "index.html"
            if target.is_file():
                self._send(target)
                return
        target = resolve_safe(self.path)
        if target is None:
            self.send_error(404, "Not Found")
            return
        self._send(target)

    def log_message(self, *args):
        pass


def main():
    port = DEFAULT_PORT
    srv = None
    # 先尝试缺省端口，失败（权限/占用）再回退
    for attempt in (port, FALLBACK_PORT):
        try:
            srv = ThreadingHTTPServer(("0.0.0.0", attempt), Handler)
            port = attempt
            break
        except OSError as e:
            if attempt == FALLBACK_PORT:
                print(f"❌ 无法绑定端口 {DEFAULT_PORT} 与回退端口 {FALLBACK_PORT}：{e}")
                sys.exit(1)
            print(f"⚠️ 端口 {DEFAULT_PORT} 绑定失败（{e}），回退到 {FALLBACK_PORT} ...")

    write_pid()
    write_port(port)
    url = f"http://localhost:{port}/" if port != 80 else "http://localhost/"
    print("=" * 50)
    print("🐉 龙族广播信息网站 · 缺省 Web 服务器已启动")
    print(f"🌐 访问地址: {url}")
    print(f"📁 站点根目录: {SITE_DIR}")
    print("=" * 50)
    srv.serve_forever()


if __name__ == "__main__":
    main()
