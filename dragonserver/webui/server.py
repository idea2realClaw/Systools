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
import hmac
import hashlib
import secrets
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
# 端口可通过 WEBUI_PORT 环境变量覆盖（默认 8080），便于测试与多实例部署
PORT = int(os.environ.get("WEBUI_PORT") or 8080)

HUB_URL = "http://127.0.0.1:3001/"
HUB_AUTH = ("longzhu", "pass456")
BBS_URL = "http://127.0.0.1:3002/bbs/"
BBS_AUTH = HUB_AUTH  # BBS 复用 Hub 的同一套账号
FTP_HOST = "127.0.0.1"
FTP_PORT = 21
BROADCAST_URL = "https://www.idea2real.cn"
BROADCAST_AUTH = ("zxd", "123456")

# ============ 对外展示地址（区别于上面内网探测地址） ============
# Hub 经 Tailscale Funnel 暴露：--set-path /hub/ -> localhost:3001
HUB_PUBLIC_URL = "https://weworkwos.tailf2b74d.ts.net/hub/"
BBS_PUBLIC_URL = "https://weworkwos.tailf2b74d.ts.net/bbs/"
# FTP 端口 21 不被 Funnel 转发，且现代浏览器已不支持 ftp:// 协议。
# 改用只读 HTTP 文件浏览服务（ftp_http_server.py, 端口 8086）经 Funnel /ftpweb/ 暴露，
# 浏览器可直接浏览下载 D:\DragonServer\ftp 的真实内容。
FTP_PUBLIC_URL = "https://weworkwos.tailf2b74d.ts.net/ftpweb/"
FTP_LAN_URL = "ftp://100.86.236.50:21"  # Tailscale 内网，供 FTP 客户端使用
# 浙大信电88论坛：IIS 老站监听 8085，经 Funnel /zju88/ 暴露
ZJU88_LOCAL_URL = "http://127.0.0.1:8085/"
ZJU88_PUBLIC_URL = "https://weworkwos.tailf2b74d.ts.net/zju88/"

# 本地广播镜像（broadcast/server.py）实际监听端口记录
WEB_PORT_FILE = TMP_DIR / "web.port"

# 广播网站维护工具 (webmgr) 操作的网站根目录，与 FTP `web` 账号家目录一致
WWW_ROOT = os.environ.get("DRAGON_WWW") or r"D:\DragonServer\www"

# ============ WebUI 登录认证（保护广播网站维护界面） ============
# 账号可通过环境变量 WEBUI_USER / WEBUI_PASS 覆盖；默认 admin/admin，请尽快修改。
WEBUI_USER = os.environ.get("WEBUI_USER") or "admin"
WEBUI_PASS = os.environ.get("WEBUI_PASS") or "admin"
WEBUI_SECRET_FILE = TMP_DIR / "webui_secret.key"
WEBUI_TOKEN_TTL = 12 * 3600  # 登录 token 有效期（秒），默认 12 小时

# 整站登录页（内联，不依赖任何静态资源，未登录也可访问）
LOGIN_PAGE_HTML = r'''<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8"/>
<meta name="viewport" content="width=device-width, initial-scale=1.0"/>
<title>龙族服务 · 登录</title>
<style>
  *{box-sizing:border-box}
  body{margin:0;height:100vh;display:flex;align-items:center;justify-content:center;
       background:#0f1220;color:#e6e9f5;font-family:system-ui,'Microsoft YaHei',sans-serif}
  .login-box{background:#1a1f35;border:1px solid #3a4a7a;border-radius:14px;
             padding:30px 28px;width:330px;box-shadow:0 10px 40px rgba(0,0,0,.5)}
  .login-box h1{font-size:19px;margin:0 0 6px}
  .login-box .sub{color:#8a91b4;font-size:13px;margin-bottom:20px}
  .inp{width:100%;padding:10px 12px;margin-bottom:12px;border-radius:8px;
       border:1px solid #3a4a7a;background:#0f1530;color:#e6e9f5;font-size:14px;outline:none}
  .inp:focus{border-color:#6ea8fe}
  .btn{width:100%;background:#6ea8fe;color:#0f1220;border:none;border-radius:8px;
       padding:11px;cursor:pointer;font-size:14px;font-weight:600}
  .btn:disabled{opacity:.6;cursor:default}
  .err{color:#ff7b7b;font-size:13px;margin-top:10px;min-height:16px;text-align:center}
</style>
</head>
<body>
<div class="login-box">
  <h1>龙族服务</h1>
  <div class="sub">请输入账号密码以进入监控面板</div>
  <input id="u" class="inp" placeholder="用户名" autocomplete="username"/>
  <input id="p" class="inp" type="password" placeholder="密码" autocomplete="current-password"/>
  <button class="btn" id="b">登录</button>
  <div id="err" class="err"></div>
</div>
<script>
const TOKEN_KEY = "webui_token";
const PREFIX = location.pathname.replace(/\/login(\/.*)?$/, "");  // Funnel /webui/ 前缀自动探测
let next = new URLSearchParams(location.search).get("next") || (PREFIX || "/");
if (!next.startsWith("/")) next = "/";
function login(){
  const u = document.getElementById("u").value;
  const p = document.getElementById("p").value;
  document.getElementById("err").textContent = "";
  const btn = document.getElementById("b"); btn.disabled = true;
  fetch(PREFIX + "/api/webmgr/login", {method:"POST", headers:{"Content-Type":"application/json"},
        body:JSON.stringify({username:u, password:p})})
    .then(r => r.json().then(j => ({ok:r.ok, j})))
    .then(({ok, j}) => {
      if (ok && j.ok && j.token){ localStorage.setItem(TOKEN_KEY, j.token); location.href = next; }
      else { document.getElementById("err").textContent = (j && j.error) || "登录失败"; }
    })
    .catch(e => { document.getElementById("err").textContent = "网络错误: " + e; })
    .finally(() => { btn.disabled = false; });
}
document.getElementById("b").onclick = login;
document.getElementById("p").addEventListener("keydown", e => { if (e.key === "Enter") login(); });
document.getElementById("u").addEventListener("keydown", e => { if (e.key === "Enter") login(); });
document.getElementById("u").focus();
</script>
</body>
</html>'''


def _load_webui_secret():
    """加载或生成 HMAC 签名密钥（持久化到 D:\tmp，重启不失效）。"""
    try:
        if WEBUI_SECRET_FILE.exists():
            s = WEBUI_SECRET_FILE.read_text().strip()
            if s:
                return s
    except Exception:
        pass
    s = secrets.token_hex(32)
    try:
        WEBUI_SECRET_FILE.write_text(s)
    except Exception:
        pass
    return s


WEBUI_SECRET = _load_webui_secret()


def make_token(user):
    """生成带过期时间与 HMAC 签名的登录 token（无状态，无需服务端存储会话）。"""
    exp = int(time.time()) + WEBUI_TOKEN_TTL
    raw = f"{user}.{exp}"
    sig = hmac.new(WEBUI_SECRET.encode(), raw.encode(), hashlib.sha256).hexdigest()
    return f"{raw}.{sig}"


def verify_token(token):
    """校验 token：签名有效、未过期、且用户名匹配。失败返回 None。"""
    if not token:
        return None
    try:
        user, exp, sig = token.split(".")
        if int(exp) < time.time():
            return None
        raw = f"{user}.{exp}"
        expected = hmac.new(WEBUI_SECRET.encode(), raw.encode(), hashlib.sha256).hexdigest()
        if hmac.compare_digest(expected, sig) and user == WEBUI_USER:
            return user
    except Exception:
        return None
    return None


def extract_token(handler):
    """从 Authorization: Bearer <token> 或 Cookie 中提取 token。"""
    auth = handler.headers.get("Authorization", "")
    if auth.startswith("Bearer "):
        return auth[len("Bearer "):].strip()
    cookie = handler.headers.get("Cookie", "")
    for part in cookie.split(";"):
        part = part.strip()
        if part.startswith("webui_token="):
            return part[len("webui_token="):]
    return None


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


def probe_bbs():
    """探测龙族 BBS 论坛（复用 Hub 账号登录，检查帖子列表 API）。"""
    t0 = time.time()
    try:
        req = Request(BBS_URL.rstrip("/") + "/api/posts", headers=basic_auth_header(*BBS_AUTH))
        with urlopen(req, timeout=5) as resp:
            body = resp.read().decode(errors="ignore")
            elapsed = round((time.time() - t0) * 1000)
            try:
                count = len(json.loads(body).get("posts", []))
            except Exception:
                count = 0
            return {
                "status": "up",
                "elapsed_ms": elapsed,
                "url": BBS_PUBLIC_URL,
                "count": count,
            }
    except HTTPError as e:
        return {
            "status": "auth-error" if e.code in (401, 403) else "down",
            "elapsed_ms": round((time.time() - t0) * 1000),
            "url": BBS_PUBLIC_URL,
            "error": f"HTTP {e.code}",
        }
    except Exception as e:
        return {
            "status": "down",
            "elapsed_ms": round((time.time() - t0) * 1000),
            "url": BBS_PUBLIC_URL,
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


def probe_zju88():
    """探测浙大信电88论坛：先查本机 IIS 8085，再查 Funnel /zju88/ 公网入口。"""
    t0 = time.time()
    result = {
        "status": "down",
        "elapsed_ms": 0,
        "url": ZJU88_PUBLIC_URL,
        "local_url": ZJU88_LOCAL_URL,
    }
    for name, url, timeout in (("local", ZJU88_LOCAL_URL, 5), ("public", ZJU88_PUBLIC_URL, 10)):
        try:
            with urlopen(url, timeout=timeout) as resp:
                body = resp.read()
                result[name] = "up"
                if name == "public":
                    text = body.decode("gb18030", errors="ignore")
                    m = re.search(r"<title[^>]*>(.*?)</title>", text, re.I | re.S)
                    if m:
                        result["title"] = re.sub(r"\s+", " ", m.group(1)).strip()
                    result["bytes"] = len(body)
        except HTTPError as e:
            result[name] = f"HTTP {e.code}"
        except Exception as e:
            result[name] = str(e)
    result["elapsed_ms"] = round((time.time() - t0) * 1000)
    if result.get("local") == "up" and result.get("public") == "up":
        result["status"] = "up"
    elif result.get("public") == "up":
        result["error"] = "本机 IIS 8085 不可达：" + str(result.get("local"))
    elif result.get("local") == "up":
        result["error"] = "公网 /zju88/ 映射不可达：" + str(result.get("public"))
    else:
        result["error"] = "本机 " + str(result.get("local")) + "；公网 " + str(result.get("public"))
    return result


def get_status():
    return {
        "hub": probe_hub("/"),
        "bbs": probe_bbs(),
        "ftp": probe_ftp(),
        "broadcast": probe_broadcast(),
        "web": probe_web(),
        "zju88": probe_zju88(),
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
    def _send_json(self, obj, code=200, extra_headers=None):
        data = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Access-Control-Allow-Origin", "*")
        if extra_headers:
            for k, v in extra_headers.items():
                self.send_header(k, v)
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

    def _require_auth(self):
        """整站统一登录校验。
        页面（非 /api/）未登录 -> 302 跳 /login?next=当前路径；
        API 未登录 -> 401 JSON。成功返回用户名，失败返回 None。"""
        user = verify_token(extract_token(self))
        if user:
            return user
        parsed = urlparse(self.path)
        # 支持 Funnel /webui/ 前缀：API 与登录跳转都带上此前缀
        prefix = "/webui" if parsed.path.startswith("/webui") else ""
        if parsed.path.startswith(prefix + "/api/"):
            self._send_json({"error": "unauthorized", "login": True}, code=401)
        else:
            self.send_response(302)
            self.send_header("Location", prefix + "/login?next=" + quote(parsed.path))
            self.send_header("Content-Length", "0")
            self.end_headers()
        return None

    def _require_webmgr_auth(self):
        """兼容旧调用，统一走整站 _require_auth（API 场景返回 401）。"""
        return self._require_auth()

    def _send_login_page(self):
        """发送内联登录页（不依赖任何静态资源，未登录也可访问）。"""
        data = LOGIN_PAGE_HTML.encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        parsed = urlparse(self.path)
        route = parsed.path
        # 规范化：/webui 补尾斜杠，否则相对资源会解析到根域
        # （Funnel 回退广播站 80 -> 404，导致静态资源缺失、界面格式错乱、无法自动刷新）。
        if route == "/webui":
            self.send_response(301)
            self.send_header("Location", "/webui/")
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        # 兼容旧书签/直链 /webmgr -> /webui/webmgr
        # （维护界面只有经 /webui/ 前缀转发时，其静态资源与 API 才能正确加载）。
        if route == "/webmgr":
            self.send_response(302)
            self.send_header("Location", "/webui/webmgr")
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        # 支持 Tailscale Funnel 路径分流：外网 /webui/xxx 原样转发到本机 8080，
        # 这里剥除 /webui 前缀后再路由（内网直连 http://localhost:8080/ 不含此前缀，不受影响）。
        if route.startswith("/webui"):
            route = route[len("/webui"):] or "/"
        qs = parse_qs(parsed.query)

        # ---- 公开路由：登录页（无需鉴权，否则整站不可达）----
        if route == "/login":
            self._send_login_page()
            return

        # ---- 整站统一登录校验：之后所有页面与接口均需合法 token ----
        if not self._require_auth():
            return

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
        if route == "/api/zju88":
            self._send_json(probe_zju88())
            return

        # ---- 广播网站维护工具 (webmgr) ----
        if route in ("/webmgr", "/webmgr/index.html"):
            self._send_file(
                str(PROJECT_ROOT / "webui" / "templates" / "webmgr.html"),
                "text/html; charset=utf-8",
            )
            return
        if route == "/api/webmgr/list":
            if not self._require_webmgr_auth():
                return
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
            if not self._require_webmgr_auth():
                return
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
        # 与 do_GET 一致：剥除 Funnel 路径分流前缀 /webui，再路由
        if route.startswith("/webui"):
            route = route[len("/webui"):] or "/"
        qs = parse_qs(parsed.query)

        if route == "/api/webmgr/login":
            try:
                length = int(self.headers.get("Content-Length", 0))
                obj = json.loads(self.rfile.read(length).decode("utf-8"))
                u = (obj.get("username") or "").strip()
                p = obj.get("password") or ""
            except Exception:
                self._send_json({"ok": False, "error": "bad request"}, code=400)
                return
            if u == WEBUI_USER and hmac.compare_digest(p, WEBUI_PASS):
                token = make_token(WEBUI_USER)
                cookie = "webui_token=%s; Path=/; Max-Age=%d; HttpOnly; SameSite=Lax" % (token, WEBUI_TOKEN_TTL)
                self._send_json({"ok": True, "token": token}, extra_headers={"Set-Cookie": cookie})
            else:
                self._send_json({"ok": False, "error": "用户名或密码错误"}, code=401)
            return

        if route == "/api/webmgr/logout":
            # token 无状态，前端删除本地 token 即可；此处同时清除 HttpOnly Cookie。
            cookie = "webui_token=; Path=/; Max-Age=0; HttpOnly; SameSite=Lax"
            self._send_json({"ok": True}, extra_headers={"Set-Cookie": cookie})
            return

        if route == "/api/webmgr/upload":
            if not self._require_webmgr_auth():
                return
            rel = qs.get("path", [""])[0]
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
            if not self._require_webmgr_auth():
                return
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
    print("🐉 龙族服务监控面板已启动（整站需登录）")
    print(f"🌐 内网访问: http://localhost:{PORT}/  （需用户名密码: {WEBUI_USER}/{WEBUI_PASS}）")
    print(f"🌐 公网访问(Funnel /webui/): https://weworkwos.tailf2b74d.ts.net/webui/")
    print("   （公网需 start_all.bat 执行 tailscale funnel --set-path=/webui/ ...）")
    print("=" * 50)
    srv.serve_forever()


if __name__ == "__main__":
    main()
