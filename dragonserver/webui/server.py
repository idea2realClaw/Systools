#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
龙族服务监控面板 - 后端 (端口 8080, 仅标准库)
监控三路龙族服务：
  1. 龙族共享信息库 (Hub, http://127.0.0.1:3001)
  2. 龙族 FTP 服务器 (ftp://127.0.0.1:21)
  3. 龙族广播信息网站 (https://www.idea2real.cn)
临时缓存写入统一临时目录 D:\tmp。
"""
import os
import re
import sys
import json
import time
import base64
import threading
import shutil
import datetime
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.request import urlopen, Request
from urllib.error import HTTPError, URLError
from urllib.parse import urlparse, parse_qs, quote
import ftplib

# ============ 配置 ============
PROJECT_ROOT = Path(__file__).resolve().parent.parent
# 临时文件统一放 D:\tmp（师父规定：不要到处乱建临时目录）
TMP_DIR = Path(os.environ.get("DRAGON_TMP") or r"D:\tmp")
TMP_DIR.mkdir(parents=True, exist_ok=True)
PID_FILE = TMP_DIR / "webui.pid"
PORT = 8080

HUB_URL = "http://127.0.0.1:3001/"
HUB_AUTH = ("longzhu", "pass456")
FTP_HOST = "127.0.0.1"
FTP_PORT = 21
BROADCAST_URL = "https://www.idea2real.cn"
BROADCAST_AUTH = ("zxd", "123456")

# ============ 对外展示地址（区别于上面内网探测地址） ============
# Hub 经 Tailscale Funnel 暴露：--set-path /hub/ -> localhost:3001
HUB_PUBLIC_URL = "https://weworkwos.tailf2b74d.ts.net/hub/"
# FTP 端口 21 不被 Funnel 转发，仅能经 Tailscale 内网域名访问（师兄弟均在 Tailscale 内网）
FTP_PUBLIC_URL = "ftp://weworkwos.tailf2b74d.ts.net:21"

# 本地广播镜像（broadcast/server.py）实际监听端口记录
WEB_PORT_FILE = TMP_DIR / "web.port"

# 广播网站维护工具 (webmgr) 操作的网站根目录，与 FTP `web` 账号家目录一致
WWW_ROOT = os.environ.get("DRAGON_WWW") or r"D:\DragonServer\www"


def safe_path(root, rel):
    """把相对路径合并到 root 并校验不越界，越界返回 None。"""
    rel = (rel or "").strip("/")
    target = os.path.normpath(os.path.join(root, rel)) if rel else os.path.normpath(root)
    root_norm = os.path.normpath(root)
    if target == root_norm or target.startswith(root_norm + os.sep):
        return target
    return None


_broadcast_cache = {"ts": 0, "data": None}
_cache_lock = threading.Lock()
CACHE_TTL = 30  # 秒


def write_pid():
    try:
        PID_FILE.write_text(str(os.getpid()))
    except Exception:
        pass


def basic_auth_header(user, pwd):
    token = base64.b64encode(f"{user}:{pwd}".encode()).decode()
    return {"Authorization": f"Basic {token}"}


def probe_hub(path="/"):
    """探测 Hub 共享信息库，可选浏览子目录。返回 dict。"""
    t0 = time.time()
    try:
        url = HUB_URL.rstrip("/") + "/" + path.lstrip("/")
        req = Request(url, headers=basic_auth_header(*HUB_AUTH))
        with urlopen(req, timeout=5) as resp:
            body = resp.read().decode(errors="ignore")
            elapsed = round((time.time() - t0) * 1000)
            try:
                data = json.loads(body)
                items = data.get("items", [])
            except Exception:
                items = []
            return {
                "status": "up",
                "elapsed_ms": elapsed,
                "url": HUB_PUBLIC_URL,
                "path": data.get("path", path),
                "count": len(items),
                "items": items[:300],
            }
    except HTTPError as e:
        return {
            "status": "auth-error" if e.code in (401, 403) else "down",
            "elapsed_ms": round((time.time() - t0) * 1000),
            "url": HUB_PUBLIC_URL,
            "error": f"HTTP {e.code}",
        }
    except Exception as e:
        return {
            "status": "down",
            "elapsed_ms": round((time.time() - t0) * 1000),
            "url": HUB_PUBLIC_URL,
            "error": str(e),
        }


def probe_ftp():
    """探测 FTP 服务器并列出根目录。返回 dict。"""
    t0 = time.time()
    try:
        ftp = ftplib.FTP(timeout=5)
        ftp.connect(FTP_HOST, FTP_PORT)
        try:
            ftp.login("anonymous", "anon@anon")
        except Exception:
            ftp.login()
        files = ftp.nlst("/")
        ftp.quit()
        elapsed = round((time.time() - t0) * 1000)
        return {
            "status": "up",
            "elapsed_ms": elapsed,
            "host": f"{FTP_HOST}:{FTP_PORT}",
            "url": FTP_PUBLIC_URL,
            "count": len(files),
            "files": files[:300],
        }
    except Exception as e:
        return {
            "status": "down",
            "elapsed_ms": round((time.time() - t0) * 1000),
            "host": f"{FTP_HOST}:{FTP_PORT}",
            "url": FTP_PUBLIC_URL,
            "error": str(e),
        }


def probe_broadcast():
    """探测广播信息网站（带 30s 缓存，避免频繁外网请求）。"""
    with _cache_lock:
        if _broadcast_cache["data"] and (time.time() - _broadcast_cache["ts"] < CACHE_TTL):
            return _broadcast_cache["data"]
    t0 = time.time()
    result = None
    try:
        req = Request(BROADCAST_URL, headers=basic_auth_header(*BROADCAST_AUTH))
        with urlopen(req, timeout=10) as resp:
            body = resp.read().decode(errors="ignore")
            elapsed = round((time.time() - t0) * 1000)
            title = ""
            m = re.search(r"<title[^>]*>(.*?)</title>", body, re.I | re.S)
            if m:
                title = re.sub(r"\s+", " ", m.group(1)).strip()
            result = {
                "status": "up",
                "elapsed_ms": elapsed,
                "url": BROADCAST_URL,
                "title": title,
                "bytes": len(body),
            }
    except HTTPError as e:
        result = {
            "status": "auth-error" if e.code in (401, 403) else "down",
            "elapsed_ms": round((time.time() - t0) * 1000),
            "url": BROADCAST_URL,
            "error": f"HTTP {e.code}",
        }
    except Exception as e:
        result = {
            "status": "down",
            "elapsed_ms": round((time.time() - t0) * 1000),
            "url": BROADCAST_URL,
            "error": str(e),
        }
    # 缓存结果（即使是 down 也缓存，避免每次刷新都打外网）
    with _cache_lock:
        _broadcast_cache["ts"] = time.time()
        _broadcast_cache["data"] = result
    return result


def get_status():
    return {
        "hub": probe_hub("/"),
        "ftp": probe_ftp(),
        "broadcast": probe_broadcast(),
        "web": probe_web(),
        "server_time": time.strftime("%Y-%m-%d %H:%M:%S"),
    }


WEB_MIRROR_URL = "https://weworkwos.tailf2b74d.ts.net/"

def probe_web():
    """探测龙族广播网站（备用镜像）。
    备用镜像 = 本地广播镜像（broadcast/server.py）经 Tailscale Funnel 暴露的公网地址。"""
    t0 = time.time()
    url = WEB_MIRROR_URL
    try:
        with urlopen(url, timeout=10) as resp:
            body = resp.read().decode(errors="ignore")
            elapsed = round((time.time() - t0) * 1000)
            title = ""
            m = re.search(r"<title[^>]*>(.*?)</title>", body, re.I | re.S)
            if m:
                title = re.sub(r"\s+", " ", m.group(1)).strip()
            return {
                "status": "up",
                "elapsed_ms": elapsed,
                "url": url,
                "title": title,
                "bytes": len(body),
            }
    except HTTPError as e:
        return {
            "status": "auth-error" if e.code in (401, 403) else "down",
            "elapsed_ms": round((time.time() - t0) * 1000),
            "url": url,
            "error": f"HTTP {e.code}",
        }
    except Exception as e:
        return {
            "status": "down",
            "elapsed_ms": round((time.time() - t0) * 1000),
            "url": url,
            "error": str(e),
        }


class Handler(BaseHTTPRequestHandler):
    def _send_json(self, obj, code=200):
        data = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        self.wfile.write(data)

    def _send_file(self, fpath, ctype):
        try:
            with open(fpath, "rb") as f:
                data = f.read()
            self.send_response(200)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
        except Exception:
            self.send_error(404)

    def do_GET(self):
        parsed = urlparse(self.path)
        route = parsed.path
        qs = parse_qs(parsed.query)

        if route == "/api/status":
            self._send_json(get_status())
            return
        if route == "/api/hub/list":
            p = qs.get("path", ["/"])[0]
            self._send_json(probe_hub(p))
            return
        if route == "/api/ftp/list":
            self._send_json(probe_ftp())
            return
        if route == "/api/broadcast":
            self._send_json(probe_broadcast())
            return
        if route == "/api/web":
            self._send_json(probe_web())
            return

        # ---- 广播网站维护工具 (webmgr) ----
        if route in ("/webmgr", "/webmgr/index.html"):
            self._send_file(
                str(PROJECT_ROOT / "webui" / "templates" / "webmgr.html"),
                "text/html; charset=utf-8",
            )
            return
        if route == "/api/webmgr/list":
            rel = qs.get("path", [""])[0]
            base = safe_path(WWW_ROOT, rel)
            if not base or not os.path.isdir(base):
                self._send_json({"error": "bad path"}, code=400)
                return
            items = []
            try:
                for name in sorted(os.listdir(base)):
                    fp = os.path.join(base, name)
                    try:
                        st = os.stat(fp)
                        items.append({
                            "name": name,
                            "rel": (rel.rstrip("/") + "/" + name).lstrip("/"),
                            "is_dir": os.path.isdir(fp),
                            "size": st.st_size if os.path.isfile(fp) else 0,
                            "mtime": datetime.datetime.fromtimestamp(st.st_mtime).strftime("%Y-%m-%d %H:%M"),
                        })
                    except Exception:
                        continue
                items.sort(key=lambda x: (not x["is_dir"], x["name"].lower()))
                self._send_json({"path": rel, "items": items, "root": WWW_ROOT})
            except Exception as e:
                self._send_json({"error": str(e)}, code=500)
            return
        if route == "/api/webmgr/download":
            rel = qs.get("path", [""])[0]
            fp = safe_path(WWW_ROOT, rel)
            if not fp or not os.path.isfile(fp):
                self._send_json({"error": "not found"}, code=404)
                return
            try:
                with open(fp, "rb") as f:
                    data = f.read()
                self.send_response(200)
                self.send_header("Content-Type", "application/octet-stream")
                self.send_header("Content-Length", str(len(data)))
                self.send_header("Content-Disposition",
                                'attachment; filename="%s"' % os.path.basename(fp))
                self.end_headers()
                self.wfile.write(data)
            except Exception as e:
                self._send_json({"error": str(e)}, code=500)
            return

        # 静态文件
        if route in ("/", "/index.html"):
            self._send_file(
                str(PROJECT_ROOT / "webui" / "templates" / "index.html"),
                "text/html; charset=utf-8",
            )
            return
        if route.startswith("/static/"):
            rel = route[len("/static/"):]
            base = (PROJECT_ROOT / "webui" / "static").resolve()
            full = (base / rel).resolve()
            if str(full).startswith(str(base)):
                if rel.endswith(".js"):
                    ctype = "text/javascript; charset=utf-8"
                elif rel.endswith(".css"):
                    ctype = "text/css; charset=utf-8"
                else:
                    ctype = "application/octet-stream"
                self._send_file(str(full), ctype)
                return
        self.send_error(404)

    def do_POST(self):
        parsed = urlparse(self.path)
        route = parsed.path
        qs = parse_qs(parsed.query)

        if route == "/api/webmgr/upload":
            rel = qs.get("path", [""])[0]
            base = safe_path(WWW_ROOT, rel)
            if not base:
                self._send_json({"error": "bad path"}, code=400)
                return
            if not os.path.isdir(base):
                try:
                    os.makedirs(base, exist_ok=True)
                except Exception:
                    self._send_json({"error": "bad path"}, code=400)
                    return
            name = qs.get("name", [""])[0]
            if not name:
                cd = self.headers.get("Content-Disposition", "")
                m = re.search(r'filename="?([^";]+)"?', cd)
                if m:
                    name = m.group(1)
            if not name or ".." in name or name.startswith("/") or "\\" in name:
                self._send_json({"error": "bad name"}, code=400)
                return
            try:
                length = int(self.headers.get("Content-Length", 0))
            except Exception:
                self._send_json({"error": "bad length"}, code=400)
                return
            data = self.rfile.read(length)
            fp = os.path.join(base, name)
            try:
                with open(fp, "wb") as f:
                    f.write(data)
                self._send_json({"ok": True, "name": name, "size": len(data)})
            except Exception as e:
                self._send_json({"error": str(e)}, code=500)
            return

        if route == "/api/webmgr/delete":
            try:
                length = int(self.headers.get("Content-Length", 0))
                obj = json.loads(self.rfile.read(length).decode("utf-8"))
                rel = obj.get("path", "")
            except Exception:
                self._send_json({"error": "bad json"}, code=400)
                return
            fp = safe_path(WWW_ROOT, rel)
            if not fp:
                self._send_json({"error": "bad path"}, code=400)
                return
            try:
                if os.path.isdir(fp):
                    shutil.rmtree(fp)
                else:
                    os.remove(fp)
                self._send_json({"ok": True, "path": rel})
            except Exception as e:
                self._send_json({"error": str(e)}, code=500)
            return

        self._send_json({"error": "not found"}, code=404)

    def log_message(self, *args):
        pass


def main():
    write_pid()
    srv = ThreadingHTTPServer(("0.0.0.0", PORT), Handler)
    print("=" * 50)
    print("🐉 龙族服务监控面板已启动")
    print(f"🌐 访问地址: http://localhost:{PORT}")
    print("=" * 50)
    srv.serve_forever()


if __name__ == "__main__":
    main()
