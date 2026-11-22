#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
龙族 BBS 论坛服务器（v2.1，2026-11-22）

- 账号来源：复用「龙族共享信息库 Hub」的 USERS（hub/sharing_server.py），单一凭证源。
- 网页认证：签名 Cookie 会话 + 自带登录页，支持「退出登录」后用其他账号重新登录。
  HTTP Basic Auth 凭据会被浏览器缓存，纯 Basic 无法真正退出，故网页改走会话；
  退出时写一棵短时标记 cookie，屏蔽浏览器自动带上的旧 Basic 凭据。
- API 认证：/api/* 继续支持 Basic Auth（兼容已发给师兄弟的 curl 示例），
  同时也接受网页会话 Cookie；会话优先，保证换账号后身份正确。
- 功能：按板块看帖、看帖详情、发帖、回帖、板块管理、发帖成功页。
- 缺省板块「畅所欲言」；旧 posts.json 自动补 board_id。
- 数据存 D:\\DragonServer\\bbs\\posts.json；会话密钥存同目录 session_secret.key。
- 端口默认 3002；Funnel 挂载 /bbs/ 时由 BBS_BASE_PATH 剥除前缀。

环境变量：
  BBS_PORT       监听端口（默认 3002）
  BBS_BASE_PATH  挂载前缀（默认 /bbs；根部署设为空）
  BBS_DATA_DIR   数据目录（默认 D:\\DragonServer\\bbs）
  DRAGON_ROOT    龙族数据根（默认 D:\\DragonServer）
  DRAGON_TMP     临时/PID 目录（默认 D:\\tmp）
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import html
import http.server
import importlib.util
import json
import os
import secrets
import sys
import urllib.parse
from datetime import datetime
from pathlib import Path

try:
    if sys.stdout is not None:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

# ============ 配置 ============
PORT = int(os.environ.get("BBS_PORT") or 3002)
BASE_PATH = os.environ.get("BBS_BASE_PATH", "/bbs").rstrip("/")
DRAGON_ROOT = os.environ.get("DRAGON_ROOT") or r"D:\DragonServer"
DATA_DIR = Path(os.environ.get("BBS_DATA_DIR") or str(Path(DRAGON_ROOT) / "bbs"))
POSTS_FILE = DATA_DIR / "posts.json"
SECRET_FILE = DATA_DIR / "session_secret.key"
TMP_ROOT = Path(os.environ.get("DRAGON_TMP") or r"D:\tmp")
PID_FILE = TMP_ROOT / "bbs.pid"

DEFAULT_BOARD_ID = 1
DEFAULT_BOARD_NAME = "畅所欲言"
# 板块管理权限：师父（服务器所有者）+ 龙竹（服务器维护者）。要放开给其他人改这里。
ADMINS = {"zxd", "longzhu"}

SESSION_COOKIE = "bbs_session"
LOGOUT_COOKIE = "bbs_logged_out"
SESSION_MAX_AGE = 30 * 24 * 3600   # 30 天
LOGOUT_MARK_AGE = 10 * 60          # 退出后屏蔽旧 Basic 凭据 10 分钟

# 显示名（与 Hub 账号对应；未列出则直接显示用户名）
DISPLAY_NAMES = {
    "zxd": "师父", "longsung": "龙松", "longzhu": "龙竹", "longmei": "龙梅",
    "longmuxin": "龙木心", "longhuoer": "龙火儿", "longtudou": "龙土豆",
    "longjinbao": "龙金宝", "longshui": "龙水珠",
}

STYLE = """
:root{--bg:#0f172a;--card:rgba(255,255,255,.05);--bd:rgba(255,255,255,.1);
      --tx:#e2e8f0;--mu:#94a3b8;--ac:#6366f1;--ok:#34d399}
*{box-sizing:border-box;margin:0;padding:0}
body{font-family:-apple-system,"PingFang SC","Microsoft YaHei",sans-serif;
     background:var(--bg);color:var(--tx);padding:1.4rem 1rem 3rem;line-height:1.65}
.wrap{max-width:860px;margin:0 auto}
header{display:flex;align-items:center;gap:.7rem;flex-wrap:wrap;margin-bottom:.3rem}
h1{font-size:1.7rem}
.spacer{flex:1}
.who{color:var(--mu);font-size:.9rem}
.btn{display:inline-block;background:var(--ac);color:#fff;text-decoration:none;
     border:0;border-radius:8px;padding:.55rem 1.1rem;cursor:pointer;font:inherit}
.btn:hover{filter:brightness(1.12)}
.btn.ghost{background:transparent;border:1px solid var(--bd);color:var(--tx)}
.btn.sm{padding:.35rem .75rem;font-size:.85rem}
.sub{color:var(--mu);font-size:.92rem;margin-bottom:1.1rem}
nav{display:flex;gap:.5rem;flex-wrap:wrap;margin-bottom:1.1rem}
nav a{color:var(--mu);text-decoration:none;border:1px solid var(--bd);
      border-radius:99px;padding:.3rem .85rem;font-size:.9rem}
nav a.on{background:var(--ac);border-color:var(--ac);color:#fff}
.card{background:var(--card);border:1px solid var(--bd);border-radius:12px;
      padding:1.1rem 1.2rem;margin-bottom:1rem}
input,textarea,select,button{font:inherit}
input,textarea,select{width:100%;background:rgba(255,255,255,.06);border:1px solid var(--bd);
      color:var(--tx);border-radius:8px;padding:.7rem;margin:.35rem 0}
label{font-size:.88rem;color:var(--mu)}
.post h3{margin:.3rem 0;color:#a5b4fc;font-size:1.08rem}
.meta,.rt{color:var(--mu);font-size:.82rem}
.tag{display:inline-block;background:rgba(99,102,241,.18);color:#c7d2fe;
     border-radius:6px;padding:.05rem .45rem;font-size:.78rem;margin-right:.45rem}
.body{white-space:pre-wrap;margin:.55rem 0;word-break:break-word}
.reply{border-left:3px solid var(--ac);padding:.4rem .8rem;margin:.5rem 0;
       background:rgba(255,255,255,.03);font-size:.9rem}
.rf{display:flex;gap:.5rem;margin-top:.7rem}
.rf input{flex:1;margin:0}
.rf button{white-space:nowrap}
.empty{color:var(--mu);text-align:center;padding:2rem}
.success{text-align:center;padding:2.4rem 1rem}
.success .mark{font-size:2.6rem;color:var(--ok)}
.success h2{margin:.5rem 0 1rem}
.success .links{display:flex;gap:.7rem;justify-content:center;margin-top:1.3rem}
.hint{color:var(--mu);font-size:.85rem;margin-top:.6rem}
.forbidden{color:#fca5a5}
"""


def load_users() -> dict:
    """从 Hub 服务端加载 USERS，确保 BBS 与 Hub 使用完全相同的用户名/密码。"""
    hub_script = Path(__file__).resolve().parent.parent / "hub" / "sharing_server.py"
    if not hub_script.is_file():
        raise RuntimeError(f"无法找到 Hub 凭证源: {hub_script}")
    spec = importlib.util.spec_from_file_location("_dragon_hub_auth", str(hub_script))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    users = getattr(module, "USERS", None)
    if not isinstance(users, dict) or not users:
        raise RuntimeError("Hub 未提供 USERS 账号表")
    return users


USERS = load_users()


def load_secret() -> bytes:
    """加载/创建会话签名密钥（持久化，服务重启后已登录的 Cookie 仍有效）。"""
    try:
        if SECRET_FILE.is_file():
            value = SECRET_FILE.read_text(encoding="ascii").strip()
            if len(value) >= 32:
                return value.encode("ascii")
    except Exception:
        pass
    value = secrets.token_hex(32)
    try:
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        SECRET_FILE.write_text(value, encoding="ascii")
    except Exception:
        pass
    return value.encode("ascii")


SESSION_SECRET = load_secret()


def write_pid() -> None:
    try:
        TMP_ROOT.mkdir(parents=True, exist_ok=True)
        PID_FILE.write_text(str(os.getpid()), encoding="ascii")
    except Exception:
        pass


def blank_db() -> dict:
    return {
        "next_id": 1,
        "next_board_id": DEFAULT_BOARD_ID + 1,
        "boards": [{"id": DEFAULT_BOARD_ID, "name": DEFAULT_BOARD_NAME,
                    "desc": "随便聊聊，什么都可以说", "builtin": True}],
        "posts": [],
    }


def read_db() -> dict:
    """读取并兼容升级旧版 posts.json（无 boards / 无 board_id）。"""
    try:
        db = json.loads(POSTS_FILE.read_text(encoding="utf-8"))
        if "posts" not in db or not isinstance(db["posts"], list):
            raise ValueError("bad schema")
    except Exception:
        return blank_db()

    boards = db.get("boards")
    if not isinstance(boards, list) or not boards:
        boards = [{"id": DEFAULT_BOARD_ID, "name": DEFAULT_BOARD_NAME,
                   "desc": "随便聊聊，什么都可以说", "builtin": True}]
    db["boards"] = boards

    ids = [b.get("id") for b in boards if isinstance(b.get("id"), int)]
    max_id = max(ids) if ids else DEFAULT_BOARD_ID
    if not isinstance(db.get("next_board_id"), int) or db["next_board_id"] <= max_id:
        db["next_board_id"] = max_id + 1
    if not isinstance(db.get("next_id"), int):
        db["next_id"] = max([p.get("id", 0) for p in db["posts"]] or [0]) + 1

    for p in db["posts"]:
        if not isinstance(p.get("board_id"), int):
            p["board_id"] = DEFAULT_BOARD_ID
    return db


def init_data() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    if not POSTS_FILE.exists():
        write_db(blank_db())
    else:
        write_db(read_db())  # 把兼容升级后的结构写回一次


def write_db(db: dict) -> None:
    tmp = POSTS_FILE.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(db, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(POSTS_FILE)  # 原子替换，避免并发写坏文件


def board_name(db: dict, board_id: int) -> str:
    for b in db.get("boards", []):
        if b.get("id") == board_id:
            return b.get("name", "未分类")
    return "未分类"


def valid_board(db: dict, board_id) -> int:
    try:
        bid = int(board_id)
    except (TypeError, ValueError):
        return DEFAULT_BOARD_ID
    if any(b.get("id") == bid for b in db.get("boards", [])):
        return bid
    return DEFAULT_BOARD_ID


def base(path: str) -> str:
    return (BASE_PATH or "") + path


def log_action(user: str, action: str, detail: str, status: int) -> None:
    try:
        log_file = DATA_DIR / "access.log"
        with log_file.open("a", encoding="utf-8") as f:
            f.write(f"[{datetime.now().isoformat()}] {user} | {action} | {detail} | {status}\n")
    except Exception:
        pass


class BBSHandler(http.server.BaseHTTPRequestHandler):
    server_version = "DragonBBS/2.1"

    # ---------- Cookie / 会话 ----------
    def parse_cookies(self) -> dict:
        out = {}
        raw = self.headers.get("Cookie", "")
        for part in raw.split(";"):
            if "=" in part:
                k, v = part.strip().split("=", 1)
                out[k] = v
        return out

    def sign_session(self, user: str) -> str:
        sig = hmac.new(SESSION_SECRET, user.encode("utf-8"), hashlib.sha256).hexdigest()
        return user + "." + sig

    def session_user(self):
        """返回有效会话用户名，无效返回 None。"""
        value = self.parse_cookies().get(SESSION_COOKIE, "")
        if "." not in value:
            return None
        user, sig = value.rsplit(".", 1)
        if user not in USERS:
            return None
        expect = hmac.new(SESSION_SECRET, user.encode("utf-8"), hashlib.sha256).hexdigest()
        return user if hmac.compare_digest(sig, expect) else None

    @staticmethod
    def _cookie(name: str, value: str, age: int) -> str:
        return (f"{name}={value}; Path={BASE_PATH or '/'}; Max-Age={age}; "
                f"HttpOnly; SameSite=Lax")

    def session_cookie(self, user: str) -> str:
        return self._cookie(SESSION_COOKIE, self.sign_session(user), SESSION_MAX_AGE)

    @staticmethod
    def clear_session_cookie() -> str:
        return BBSHandler._cookie(SESSION_COOKIE, "", 0)

    @staticmethod
    def logout_marker_cookie() -> str:
        return BBSHandler._cookie(LOGOUT_COOKIE, "1", LOGOUT_MARK_AGE)

    @staticmethod
    def clear_logout_marker_cookie() -> str:
        return BBSHandler._cookie(LOGOUT_COOKIE, "", 0)

    def has_logout_marker(self) -> bool:
        return self.parse_cookies().get(LOGOUT_COOKIE) == "1"

    def cookie_path_prefix(self) -> str:
        return (BASE_PATH or "") + "/"

    def safe_next(self, value) -> str:
        """防开放重定向：只允许本站 BBS 路径。"""
        prefix = self.cookie_path_prefix()
        if isinstance(value, str) and value.startswith(prefix) and not value.startswith("//"):
            return value
        return base("/")

    # ---------- 基础工具 ----------
    def do_AUTHHEAD(self) -> None:
        body = json.dumps({"error": "Unauthorized", "hint": "请用 Hub 相同的用户名/密码登录"}).encode()
        self.send_response(401)
        self.send_header("WWW-Authenticate", 'Basic realm="Dragon BBS"')
        self.send_header("Content-type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def check_auth(self):
        """会话优先；无会话时才看 Basic Auth（兼容 API 脚本与老浏览器）。"""
        user = self.session_user()
        if user:
            return True, user
        header = self.headers.get("Authorization")
        if not header:
            return False, None
        try:
            auth_type, data = header.split(" ", 1)
            if auth_type.lower() != "basic":
                return False, None
            user, pwd = base64.b64decode(data).decode("utf-8").split(":", 1)
            if user in USERS and USERS[user] == pwd:
                return True, user
        except Exception:
            pass
        return False, None

    def parse_path(self) -> str:
        raw = self.path.split("?", 1)[0]
        path = urllib.parse.unquote(raw)
        if BASE_PATH:
            if path == BASE_PATH or path == BASE_PATH + "/":
                path = "/"
            elif path.startswith(BASE_PATH + "/"):
                path = path[len(BASE_PATH):]
        return path if path.startswith("/") else "/" + path

    def query(self) -> dict:
        if "?" not in self.path:
            return {}
        return {k: v[0] for k, v in urllib.parse.parse_qs(
            self.path.split("?", 1)[1], keep_blank_values=True).items()}

    def extra_cookies(self):
        return getattr(self, "_extra_cookies", [])

    def send_json(self, obj, status: int = 200) -> None:
        body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        for c in self.extra_cookies():
            self.send_header("Set-Cookie", c)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def send_html(self, text: str, status: int = 200) -> None:
        body = text.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-type", "text/html; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        for c in self.extra_cookies():
            self.send_header("Set-Cookie", c)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def redirect(self, location: str, cookies=None, status: int = 302) -> None:
        body = f"Redirecting to {html.escape(location)}".encode("utf-8")
        self.send_response(status)
        self.send_header("Location", location)
        self.send_header("Content-type", "text/html; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        for c in (cookies or []):
            self.send_header("Set-Cookie", c)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def read_body(self) -> dict:
        ctype = self.headers.get("Content-Type", "")
        n = int(self.headers.get("Content-Length", 0) or 0)
        raw = self.rfile.read(n).decode("utf-8", errors="replace") if n > 0 else ""
        if "application/json" in ctype:
            try:
                return json.loads(raw) if raw else {}
            except Exception:
                return {}
        return {k: v[0] for k, v in urllib.parse.parse_qs(raw, keep_blank_values=True).items()}

    def wants_json(self, data: dict) -> bool:
        ctype = self.headers.get("Content-Type", "")
        if "application/json" in ctype:
            return True
        if str(data.get("format", "")).lower() == "json":
            return True
        accept = self.headers.get("Accept", "")
        return "application/json" in accept and "text/html" not in accept

    def reply(self, data: dict, html_text: str, json_obj: dict, status: int = 200) -> None:
        if self.wants_json(data):
            self.send_json(json_obj, status)
        else:
            self.send_html(html_text, status)

    # ---------- 页面 ----------
    def layout(self, user: str, body: str, active: int | None = None,
               title: str = "龙族 BBS", show_compose: bool = True,
               logged_in: bool = True) -> str:
        db = read_db()
        boards = db["boards"]
        nav = "<a href='" + base("/") + ("' class='on'>" if active is None else "'>") + "全部帖子</a>"
        for b in boards:
            on = " class='on'" if active == b.get("id") else ""
            nav += (f"<a href='{base('/board/' + str(b['id']))}'{on}>"
                    f"{html.escape(b.get('name', ''))}</a>")
        who = compose = logout = ""
        if logged_in:
            if user in ADMINS:
                nav += f"<a href='{base('/admin')}'>板块管理</a>"
            who = f"<span class='who'>{html.escape(DISPLAY_NAMES.get(user, user))}</span>"
            if show_compose:
                target = base("/new")
                if active is not None:
                    target += "?board=" + str(active)
                compose = f"<a class='btn' href='{target}'>＋ 发新帖</a>"
            logout = (f"<a class='btn ghost sm' href='{base('/logout')}'>"
                      f"退出登录</a>")
        return f"""<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{html.escape(title)}</title><style>{STYLE}</style></head><body><div class="wrap">
<header><h1>🐉 龙族 BBS</h1><div class="spacer"></div>
{who}{compose}{logout}</header>
<div class="sub">与龙族共享信息库相同账号登录 · 师父与师兄弟的公告板</div>
<nav>{nav}</nav>
{body}
</div></body></html>"""

    def render_login(self, error: str = "", next_path: str | None = None) -> str:
        nxt = html.escape(self.safe_next(next_path or base("/")), quote=True)
        err = f"<p class='forbidden'>{html.escape(error)}</p>" if error else ""
        body = f"""<div class="card" style="max-width:430px;margin:1.6rem auto">
<b style="font-size:1.1rem">登录龙族 BBS</b>
<div class="hint">用共享信息库同一套账号登录。退出后可以换其他账号。</div>
{err}
<form method="post" action="{base('/login')}">
<input type="hidden" name="next" value="{nxt}">
<label>用户名</label><input name="username" autocomplete="username" required>
<label>密码</label><input name="password" type="password"
 autocomplete="current-password" required>
<button type="submit" style="margin-top:.8rem">登录</button></form></div>"""
        return self.layout("", body, title="登录 - 龙族 BBS", logged_in=False)

    def render_posts(self, user: str, board_id: int | None) -> str:
        db = read_db()
        posts = [p for p in db["posts"]
                 if board_id is None or p.get("board_id", DEFAULT_BOARD_ID) == board_id]
        posts = sorted(posts, key=lambda p: p.get("id", 0), reverse=True)
        rows = []
        for p in posts:
            replies = p.get("replies", [])
            bid = p.get("board_id", DEFAULT_BOARD_ID)
            rows.append(
                "<article class='post card'>"
                f"<div class='meta'><span class='tag'>{html.escape(board_name(db, bid))}</span>"
                f"#{p['id']} · {html.escape(p.get('author_cn') or p['author'])} · "
                f"{html.escape(p['time'])} · {len(replies)} 回复</div>"
                f"<h3>{html.escape(p['title'])}</h3>"
                f"<div class='body'>{html.escape(p['content'])}</div>"
                + "".join(
                    f"<div class='reply'><b>{html.escape(r.get('author_cn') or r['author'])}</b> "
                    f"<span class='rt'>{html.escape(r['time'])}</span><br>"
                    f"{html.escape(r['content'])}</div>"
                    for r in replies
                )
                + f"<form class='rf' method='post' action='{base('/api/posts/' + str(p['id']) + '/reply')}'>"
                "<input name='content' placeholder='回复内容...' required>"
                "<button type='submit'>回复</button></form></article>"
            )
        if board_id is None:
            empty = "还没有帖子，点右上角「发新帖」来发第一帖吧。"
        else:
            empty = f"「{html.escape(board_name(db, board_id))}」板块还没有帖子，点右上角发一帖吧。"
        body = "".join(rows) or f"<p class='empty'>{empty}</p>"
        return self.layout(user, body, active=board_id)

    def render_new(self, user: str, board_id: int) -> str:
        db = read_db()
        options = "".join(
            f"<option value='{b['id']}'{' selected' if b['id'] == board_id else ''}>"
            f"{html.escape(b.get('name', ''))}</option>" for b in db["boards"]
        )
        body = f"""<div class="card"><b>发表新帖</b>
<form method="post" action="{base('/api/posts')}">
<label>板块</label><select name="board_id">{options}</select>
<label>标题</label><input name="title" placeholder="标题" required>
<label>正文</label><textarea name="content" rows="6" placeholder="正文内容..." required></textarea>
<div style="display:flex;gap:.6rem;margin-top:.8rem">
<button type="submit">发帖</button>
<a class="btn ghost" href="{base('/')}">取消</a></div>
</form></div>"""
        return self.layout(user, body, active=board_id, title="发新帖 - 龙族 BBS", show_compose=False)

    def render_success(self, user: str, message: str, detail: str, links: list[tuple[str, str]]) -> str:
        link_html = "".join(
            f"<a class='btn' href='{html.escape(url)}'>{html.escape(text)}</a>"
            for text, url in links
        )
        body = f"""<div class="card success"><div class="mark">✅</div>
<h2>{html.escape(message)}</h2>
<div>{detail}</div>
<div class="links">{link_html}</div>
<div class="hint">5 秒后自动返回 BBS 首页</div></div>
<meta http-equiv="refresh" content="5;url={html.escape(base('/'))}">"""
        return self.layout(user, body, title=message + " - 龙族 BBS")

    def render_admin(self, user: str, error: str = "") -> str:
        db = read_db()
        rows = "".join(
            f"<tr><td>{b['id']}</td><td>{html.escape(b.get('name',''))}</td>"
            f"<td>{html.escape(b.get('desc',''))}</td>"
            f"<td>{'内置' if b.get('builtin') else '自建'}</td></tr>"
            for b in db["boards"]
        )
        err = f"<p class='forbidden'>{html.escape(error)}</p>" if error else ""
        body = f"""{err}<div class="card"><b>现有板块</b>
<table style="width:100%;border-collapse:collapse;margin-top:.6rem;font-size:.92rem">
<tr style="color:var(--mu);text-align:left"><th>ID</th><th>名称</th><th>说明</th><th>来源</th></tr>
{rows}</table></div>
<div class="card"><b>新增板块</b>
<form method="post" action="{base('/api/boards')}">
<label>板块名称</label><input name="name" placeholder="例如：技术交流" required>
<label>板块说明（可选）</label><input name="desc" placeholder="一句话说明这个板块聊什么">
<button type="submit" style="margin-top:.6rem">新增板块</button></form></div>"""
        return self.layout(user, body, title="板块管理 - 龙族 BBS", show_compose=False)

    # ---------- 认证分流 ----------
    def auth_or_redirect(self, path: str):
        """网页：有会话直接用；退出的标记屏蔽浏览器缓存的 Basic；否则跳登录页。
        返回 (user or None)；已处理响应则返回 None 由调用方 return。
        """
        session = self.session_user()
        ok, user = self.check_auth()
        if self.has_logout_marker() and session is None:
            ok = False  # 退出后，不认浏览器自动带上的旧 Basic 凭据
        if not ok:
            nxt = self.safe_next(self.path)
            target = base("/login") + "?" + urllib.parse.urlencode({"next": nxt})
            self.redirect(target)
            return None
        if session is None:
            # 通过 Basic 访问网页（老链接/curl）：顺手建会话，之后走登录态
            self._extra_cookies.append(self.session_cookie(user))
        return user

    # ---------- GET ----------
    def do_GET(self) -> None:
        self._extra_cookies = []
        path = self.parse_path()
        if path == "/login":
            self.send_html(self.render_login(next_path=self.query().get("next", "")))
            return
        if path == "/logout":
            self.logout_user = self.session_user() or "-"
            self.redirect(base("/login"), cookies=[
                self.clear_session_cookie(), self.logout_marker_cookie()])
            return

        is_api = path.startswith("/api/")
        if not is_api:
            user = self.auth_or_redirect(path)
            if user is None:
                return
        else:
            ok, user = self.check_auth()
            if not ok:
                self.do_AUTHHEAD()
                return
        try:
            if path in ("/", "/index.html"):
                self.send_html(self.render_posts(user, None))
                log_action(user, "PAGE", path, 200)
                return
            if path == "/new":
                bid = valid_board(read_db(), self.query().get("board", DEFAULT_BOARD_ID))
                self.send_html(self.render_new(user, bid))
                return
            if path == "/admin":
                if user not in ADMINS:
                    self.send_html(self.layout(
                        user, "<div class='card forbidden'>403 只有管理员可以进入板块管理。</div>",
                        title="无权访问"), 403)
                    return
                self.send_html(self.render_admin(user, self.query().get("error", "")))
                return
            if path.startswith("/board/"):
                raw = path[len("/board/"):].rstrip("/")
                bid = valid_board(read_db(), raw)
                self.send_html(self.render_posts(user, bid))
                return
            if path == "/api/boards":
                self.send_json({"boards": read_db()["boards"]})
                return
            if path == "/api/posts":
                db = read_db()
                q = self.query()
                posts = db["posts"]
                if "board_id" in q:
                    bid = valid_board(db, q["board_id"])
                    posts = [p for p in posts if p.get("board_id", DEFAULT_BOARD_ID) == bid]
                self.send_json({"posts": sorted(posts, key=lambda p: p.get("id", 0), reverse=True)})
                log_action(user, "LIST", path, 200)
                return
            if path.startswith("/api/posts/"):
                pid = path[len("/api/posts/"):].rstrip("/")
                post = next((p for p in read_db()["posts"] if str(p.get("id")) == pid), None)
                if post:
                    self.send_json(post)
                else:
                    self.send_json({"error": "not found"}, 404)
                return
            self.send_json({"error": "not found"}, 404)
        except Exception as e:
            self.send_json({"error": str(e)}, 500)

    # ---------- POST ----------
    def do_POST(self) -> None:
        self._extra_cookies = []
        path = self.parse_path()
        if path == "/login":
            data = self.read_body()
            user = str(data.get("username", "")).strip()
            pwd = str(data.get("password", ""))
            nxt = self.safe_next(data.get("next", ""))
            if user in USERS and USERS[user] == pwd:
                log_action(user, "LOGIN", "form", 200)
                self.redirect(nxt, cookies=[
                    self.session_cookie(user), self.clear_logout_marker_cookie()])
            else:
                log_action(user or "-", "LOGIN_FAIL", "form", 401)
                self.send_html(self.render_login(
                    error="用户名或密码不正确，请重试", next_path=nxt), 401)
            return

        is_api = path.startswith("/api/")
        if not is_api:
            user = self.auth_or_redirect(path)
            if user is None:
                return
        else:
            ok, user = self.check_auth()
            if not ok:
                self.do_AUTHHEAD()
                return
        try:
            data = self.read_body()

            if path == "/api/posts":
                title = str(data.get("title", "")).strip()
                content = str(data.get("content", "")).strip()
                if not title or not content:
                    self.reply(data, self.layout(
                        user, "<div class='card forbidden'>标题和正文不能为空，请返回重填。</div>"),
                        {"error": "标题和正文不能为空"}, 400)
                    return
                db = read_db()
                bid = valid_board(db, data.get("board_id", DEFAULT_BOARD_ID))
                post = {
                    "id": db["next_id"],
                    "title": title,
                    "content": content,
                    "author": user,
                    "author_cn": DISPLAY_NAMES.get(user, user),
                    "board_id": bid,
                    "time": datetime.now().isoformat(timespec="seconds"),
                    "replies": [],
                }
                db["next_id"] += 1
                db["posts"].append(post)
                write_db(db)
                log_action(user, "POST", f"#{post['id']} [{board_name(db, bid)}] {title}", 200)
                detail = (f"《{html.escape(title)}》已发布到「{html.escape(board_name(db, bid))}」板块")
                page = self.render_success(user, "发帖成功", detail, [
                    ("查看该帖", base("/board/" + str(bid))),
                    ("返回 BBS", base("/")),
                ])
                self.reply(data, page, {"status": "success", "message": "发帖成功", "post": post})
                return

            if path.startswith("/api/posts/") and path.endswith("/reply"):
                pid = path[len("/api/posts/"):-len("/reply")]
                content = str(data.get("content", "")).strip()
                if not content:
                    self.reply(data, self.layout(
                        user, "<div class='card forbidden'>回复内容不能为空。</div>"),
                        {"error": "回复内容不能为空"}, 400)
                    return
                db = read_db()
                post = next((p for p in db["posts"] if str(p.get("id")) == pid), None)
                if not post:
                    self.reply(data, self.layout(user, "<div class='card forbidden'>帖子不存在。</div>"),
                               {"error": "not found"}, 404)
                    return
                post.setdefault("replies", []).append({
                    "author": user,
                    "author_cn": DISPLAY_NAMES.get(user, user),
                    "content": content,
                    "time": datetime.now().isoformat(timespec="seconds"),
                })
                write_db(db)
                log_action(user, "REPLY", f"#{pid}", 200)
                bid = post.get("board_id", DEFAULT_BOARD_ID)
                page = self.render_success(user, "回复成功", f"已回复《{html.escape(post['title'])}》", [
                    ("回到板块", base("/board/" + str(bid))),
                    ("返回 BBS", base("/")),
                ])
                self.reply(data, page, {"status": "success", "message": "回复成功", "post": post})
                return

            if path == "/api/boards":
                if user not in ADMINS:
                    self.reply(data, self.layout(
                        user, "<div class='card forbidden'>403 只有管理员可以新增板块。</div>"),
                        {"error": "forbidden"}, 403)
                    return
                name = str(data.get("name", "")).strip()
                desc = str(data.get("desc", "")).strip()
                if not name:
                    self.reply(data, self.render_admin(user, "板块名称不能为空"),
                               {"error": "板块名称不能为空"}, 400)
                    return
                db = read_db()
                if any(b.get("name") == name for b in db["boards"]):
                    self.reply(data, self.render_admin(user, "该板块已存在"),
                               {"error": "板块已存在"}, 400)
                    return
                board = {"id": db["next_board_id"], "name": name,
                         "desc": desc, "builtin": False}
                db["next_board_id"] += 1
                db["boards"].append(board)
                write_db(db)
                log_action(user, "BOARD", f"#{board['id']} {name}", 200)
                page = self.render_success(user, "板块创建成功",
                                           f"新板块「{html.escape(name)}」已添加", [
                                               ("进入新板块", base("/board/" + str(board["id"]))),
                                               ("继续管理", base("/admin")),
                                           ])
                self.reply(data, page, {"status": "success", "message": "板块创建成功", "board": board})
                return

            self.send_json({"error": "not found"}, 404)
        except Exception as e:
            self.send_json({"error": str(e)}, 500)

    def log_message(self, fmt, *args):
        pass


def main() -> None:
    init_data()
    write_pid()
    with http.server.ThreadingHTTPServer(("", PORT), BBSHandler) as httpd:
        print("=" * 60)
        print("🐉 龙族 BBS 论坛服务器 v2.1（会话登录版）")
        print("=" * 60)
        print(f"📍 本地/内网: http://localhost:{PORT}{BASE_PATH}/")
        if BASE_PATH:
            print(f"🌐 公网挂载: https://weworkwos.tailf2b74d.ts.net{BASE_PATH}/ （Funnel --set-path={BASE_PATH}/）")
        print(f"📁 数据目录: {DATA_DIR}")
        print(f"👥 账号来源: hub/sharing_server.py USERS（共 {len(USERS)} 人，与 Hub 相同）")
        print(f"🧩 缺省板块: {DEFAULT_BOARD_NAME}")
        print("✅ 功能: 会话登录 / 退出换号 / 按板块看帖 / 发帖 / 回帖 / 板块管理")
        print("=" * 60)
        httpd.serve_forever()


if __name__ == "__main__":
    main()
