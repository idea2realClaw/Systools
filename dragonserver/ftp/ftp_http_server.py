#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
FTP HTTP Browser - read-only HTTP file browser for the FTP share directory.

Why: Tailscale Funnel does NOT forward FTP port 21, and modern browsers no
longer support the ftp:// scheme. This exposes D:\\DragonServer\\ftp over plain
HTTP so any browser can browse and download the files directly.

Port 8086 (override FTP_HTTP_PORT). Basic Auth (default longzhu/pass456).
READ-ONLY: directory listing + file download only, no upload/delete.
Path traversal is blocked by resolving against the configured root.
"""
import os
import sys
import base64
import hmac
import html
import datetime
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, unquote, quote

DRAGON_ROOT = os.environ.get("DRAGON_ROOT") or r"D:\DragonServer"
ROOT = Path(os.environ.get("FTP_HTTP_ROOT") or str(Path(DRAGON_ROOT) / "ftp")).resolve()
PORT = int(os.environ.get("FTP_HTTP_PORT") or 8086)
USER = os.environ.get("FTP_HTTP_USER") or "longzhu"
PASS = os.environ.get("FTP_HTTP_PASS") or "pass456"

PID_FILE = Path(os.environ.get("DRAGON_TMP") or r"D:\tmp") / "ftphttp.pid"

try:
    if sys.stdout is not None:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

STYLE = """
<style>
body{font-family:system-ui,'Microsoft YaHei',sans-serif;margin:0;padding:24px;background:#0f1220;color:#e6e9f5}
a{color:#6ea8fe;text-decoration:none} a:hover{text-decoration:underline}
h1{font-size:20px;margin:0 0 4px} .path{color:#8a91b4;font-size:13px;margin-bottom:18px;word-break:break-all}
table{border-collapse:collapse;width:100%;max-width:1000px} th,td{text-align:left;padding:8px 10px;border-bottom:1px solid #2a3358;font-size:14px}
th{color:#8a91b4;font-weight:500} .size{text-align:right;color:#8a91b4} .name a{color:#e6e9f5}
tr:hover{background:#1a1f35} .foot{margin-top:18px;color:#8a91b4;font-size:12px}
</style>
"""


def human_size(n):
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if n < 1024 or unit == "TB":
            return f"{n:.0f} {unit}" if unit == "B" else f"{n:.1f} {unit}"
        n /= 1024.0


def authorized(handler):
    header = handler.headers.get("Authorization", "")
    if not header.startswith("Basic "):
        return False
    try:
        user, pwd = base64.b64decode(header[6:]).decode("utf-8").split(":", 1)
    except Exception:
        return False
    return hmac.compare_digest(user, USER) and hmac.compare_digest(pwd, PASS)


def safe_target(rel):
    """Map a URL path fragment to a filesystem path inside ROOT, or None."""
    rel = unquote(rel).lstrip("/")
    target = (ROOT / rel).resolve() if rel else ROOT
    if target == ROOT or str(target).startswith(str(ROOT) + os.sep):
        return target
    return None


class Handler(BaseHTTPRequestHandler):
    def _auth_required(self):
        self.send_response(401)
        self.send_header("WWW-Authenticate", 'Basic realm="Dragon FTP (read-only)"')
        self.send_header("Content-Type", "text/html; charset=utf-8")
        data = "<html><body>401 Unauthorized</body></html>".encode()
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_HEAD(self):
        if not authorized(self):
            self._auth_required()
            return
        self._handle(head_only=True)

    def do_GET(self):
        if not authorized(self):
            self._auth_required()
            return
        self._handle(head_only=False)

    def _handle(self, head_only=False):
        path = urlparse(self.path).path
        target = safe_target(path)
        if target is None:
            self.send_error(403)
            return
        if not target.exists():
            self.send_error(404)
            return

        if target.is_dir():
            self._list_dir(target, path)
        elif target.is_file():
            self._send_file(target, head_only)
        else:
            self.send_error(404)

    def _list_dir(self, directory, url_path):
        parts = [p for p in url_path.split("/") if p]
        rel = "/".join(quote(p) for p in parts)
        rows = []
        if parts:
            parent = "/".join(quote(p) for p in parts[:-1])
            rows.append(
                '<tr><td>📁</td><td class="name"><a href="/%s/">../ (parent)</a></td>'
                '<td class="size">—</td><td class="size">—</td></tr>' % parent
            )
        try:
            entries = sorted(directory.iterdir(), key=lambda p: (not p.is_dir(), p.name.lower()))
        except Exception as e:
            self.send_error(500, str(e))
            return
        for entry in entries:
            try:
                st = entry.stat()
                is_dir = entry.is_dir()
                name = quote(entry.name)
                href = f"/{rel}/{name}/" if is_dir else f"/{rel}/{name}"
                icon = "📂" if is_dir else "📄"
                size = "—" if is_dir else human_size(st.st_size)
                mtime = datetime.datetime.fromtimestamp(st.st_mtime).strftime("%Y-%m-%d %H:%M")
                rows.append(
                    '<tr><td>%s</td><td class="name"><a href="%s">%s</a></td>'
                    '<td class="size">%s</td><td class="size">%s</td></tr>'
                    % (icon, href, html.escape(entry.name), size, mtime)
                )
            except Exception:
                continue
        body = (
            "<!DOCTYPE html><html><head><meta charset='utf-8'>"
            "<title>Dragon FTP - files</title>" + STYLE + "</head><body>"
            "<h1>🐉 龙族 FTP · 文件浏览</h1>"
            "<div class='path'>/%s</div>"
            "<table><tr><th></th><th>名称</th><th style='text-align:right'>大小</th>"
            "<th style='text-align:right'>修改时间</th></tr>%s</table>"
            "<div class='foot'>只读浏览 · 点击文件名下载 · 需先连 Tailscale 或在公网经 Funnel 访问</div>"
            "</body></html>" % (html.escape("/".join(parts) or "/"), "".join(rows))
        ).encode("utf-8")
        self._send_bytes(200, "text/html; charset=utf-8", body)

    def _send_file(self, fp, head_only=False):
        try:
            size = fp.stat().st_size
        except Exception:
            self.send_error(404)
            return
        self.send_response(200)
        self.send_header("Content-Type", "application/octet-stream")
        self.send_header("Content-Length", str(size))
        self.send_header("Content-Disposition", 'attachment; filename="%s"' % quote(fp.name))
        self.end_headers()
        if head_only:
            return
        try:
            with fp.open("rb") as f:
                while True:
                    chunk = f.read(1024 * 1024)
                    if not chunk:
                        break
                    self.wfile.write(chunk)
        except (BrokenPipeError, ConnectionResetError):
            pass
        except Exception:
            pass

    def _send_bytes(self, code, ctype, data):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *args):
        pass


def main():
    try:
        PID_FILE.parent.mkdir(parents=True, exist_ok=True)
        PID_FILE.write_text(str(os.getpid()))
    except Exception:
        pass
    srv = ThreadingHTTPServer(("0.0.0.0", PORT), Handler)
    print(f"Dragon FTP HTTP browser listening on 0.0.0.0:{PORT}")
    print(f"  root      : {ROOT}")
    print(f"  auth      : {USER} / {PASS}")
    print(f"  public    : https://weworkwos.tailf2b74d.ts.net/ftpweb/")
    srv.serve_forever()


if __name__ == "__main__":
    main()
