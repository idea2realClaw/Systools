#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
龙族 BBS 论坛服务器

- 复用「龙族共享信息库 Hub」的同一套账号（HTTP Basic Auth），
  用户名/密码直接从 hub/sharing_server.py 的 USERS 读取，保持单一凭证源。
- 功能：登录、看帖列表、看帖详情、发帖、回帖。
- 数据存 D:\\DragonServer\\bbs\\posts.json（遵循师父的数据目录规范）。
- 端口默认 3002；挂载到 Funnel /bbs/ 时由 BBS_BASE_PATH 剥除前缀。

环境变量：
  BBS_PORT       监听端口（默认 3002）
  BBS_BASE_PATH  挂载前缀（默认 /bbs；根部署设为空）
  BBS_DATA_DIR   数据目录（默认 D:\\DragonServer\\bbs）
  DRAGON_ROOT    龙族数据根（默认 D:\\DragonServer）
  DRAGON_TMP     临时/PID 目录（默认 D:\\tmp）
"""
from __future__ import annotations

import base64
import html
import http.server
import importlib.util
import json
import os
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
TMP_ROOT = Path(os.environ.get("DRAGON_TMP") or r"D:\tmp")
PID_FILE = TMP_ROOT / "bbs.pid"

# 显示名（与 Hub 账号对应；未列出则直接显示用户名）
DISPLAY_NAMES = {
    "zxd": "师父", "longsung": "龙松", "longzhu": "龙竹", "longmei": "龙梅",
    "longmuxin": "龙木心", "longhuoer": "龙火儿", "longtudou": "龙土豆",
    "longjinbao": "龙金宝", "longshui": "龙水珠",
}


def load_users() -> dict:
    """从 Hub 服务端加载 USERS，确保 BBS 与 Hub 使用完全相同的用户名/密码。"""
    hub_script = Path(__file__).resolve().parent.parent / "hub" / "sharing_server.py"
    if not hub_script.is_file():
        raise RuntimeError(f"无法找到 Hub 凭证源: {hub_script}")
    spec = importlib.util.spec_from_file_location("_dragon_hub_auth", str(hub_script))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)  # sharing_server 的 main() 受 __name__ 保护，不会启动服务
    users = getattr(module, "USERS", None)
    if not isinstance(users, dict) or not users:
        raise RuntimeError("Hub 未提供 USERS 账号表")
    return users


USERS = load_users()


def write_pid() -> None:
    try:
        TMP_ROOT.mkdir(parents=True, exist_ok=True)
        PID_FILE.write_text(str(os.getpid()), encoding="ascii")
    except Exception:
        pass


def init_data() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    if not POSTS_FILE.exists():
        POSTS_FILE.write_text(json.dumps({"next_id": 1, "posts": []}, ensure_ascii=False, indent=2), encoding="utf-8")


def read_db() -> dict:
    try:
        db = json.loads(POSTS_FILE.read_text(encoding="utf-8"))
        if "posts" not in db or "next_id" not in db:
            raise ValueError("bad schema")
        return db
    except Exception:
        return {"next_id": 1, "posts": []}


def write_db(db: dict) -> None:
    tmp = POSTS_FILE.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(db, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(POSTS_FILE)  # 原子替换，避免并发写坏文件


def log_action(user: str, action: str, detail: str, status: int) -> None:
    try:
        log_file = DATA_DIR / "access.log"
        with log_file.open("a", encoding="utf-8") as f:
            f.write(f"[{datetime.now().isoformat()}] {user} | {action} | {detail} | {status}\n")
    except Exception:
        pass


class BBSHandler(http.server.BaseHTTPRequestHandler):
    server_version = "DragonBBS/1.0"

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

    def send_json(self, obj, status: int = 200) -> None:
        body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def send_html(self, text: str, status: int = 200) -> None:
        body = text.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-type", "text/html; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def read_json_body(self) -> dict:
        try:
            n = int(self.headers.get("Content-Length", 0))
            if n <= 0:
                return {}
            return json.loads(self.rfile.read(n).decode("utf-8"))
        except Exception:
            return {}

    # ---------- 页面 ----------
    def render_page(self, user: str) -> str:
        db = read_db()
        posts = sorted(db["posts"], key=lambda p: p["id"], reverse=True)
        rows = []
        for p in posts:
            replies = p.get("replies", [])
            rows.append(
                "<article class='post'>"
                f"<div class='meta'>#{p['id']} · {html.escape(p.get('author_cn') or p['author'])} · {html.escape(p['time'])} · {len(replies)} 回复</div>"
                f"<h3>{html.escape(p['title'])}</h3>"
                f"<div class='body'>{html.escape(p['content'])}</div>"
                + "".join(
                    f"<div class='reply'><b>{html.escape(r.get('author_cn') or r['author'])}</b> "
                    f"<span class='rt'>{html.escape(r['time'])}</span><br>{html.escape(r['content'])}</div>"
                    for r in replies
                )
                + f"<form class='rf' method='post' action='{BASE_PATH or ''}/api/posts/{p['id']}/reply'>"
                "<input name='content' placeholder='回复内容...' required>"
                "<button type='submit'>回复</button></form>"
                "</article>"
            )
        posts_html = "".join(rows) or "<p class='empty'>还没有帖子，来发第一帖吧。</p>"
        return f"""<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>龙族 BBS</title>
<style>
:root{{--bg:#0f172a;--card:rgba(255,255,255,.05);--bd:rgba(255,255,255,.1);--tx:#e2e8f0;--mu:#94a3b8;--ac:#6366f1}}
*{{box-sizing:border-box;margin:0;padding:0}}
body{{font-family:-apple-system,"PingFang SC",sans-serif;background:var(--bg);color:var(--tx);padding:2rem 1rem;line-height:1.6}}
.wrap{{max-width:820px;margin:0 auto}}
h1{{font-size:1.8rem;margin-bottom:.2rem}} .sub{{color:var(--mu);margin-bottom:1.5rem}}
.card{{background:var(--card);border:1px solid var(--bd);border-radius:12px;padding:1.2rem;margin-bottom:1rem}}
input,textarea,button{{font:inherit}}
input,textarea{{width:100%;background:rgba(255,255,255,.06);border:1px solid var(--bd);color:var(--tx);border-radius:8px;padding:.7rem;margin:.4rem 0}}
button{{background:var(--ac);color:#fff;border:0;border-radius:8px;padding:.6rem 1.2rem;cursor:pointer}}
.post h3{{margin:.3rem 0;color:#a5b4fc}} .meta,.rt{{color:var(--mu);font-size:.82rem}}
.body{{white-space:pre-wrap;margin:.5rem 0}}
.reply{{border-left:3px solid var(--ac);padding:.4rem .8rem;margin:.5rem 0;background:rgba(255,255,255,.03);font-size:.92rem}}
.rf{{display:flex;gap:.5rem;margin-top:.6rem}} .rf input{{flex:1;margin:0}}
.empty{{color:var(--mu);text-align:center;padding:2rem}}
.who{{float:right;color:var(--mu);font-size:.9rem}}
</style></head><body><div class="wrap">
<h1>🐉 龙族 BBS</h1>
<div class="who">当前登录：{html.escape(DISPLAY_NAMES.get(user, user))}</div>
<div class="sub">与龙族共享信息库相同的账号登录 · 师父与师兄弟的公告板</div>
<div class="card"><b>发表新帖</b>
<form method="post" action="{BASE_PATH or ''}/api/posts">
<input name="title" placeholder="标题" required>
<textarea name="content" rows="3" placeholder="正文内容..." required></textarea>
<button type="submit">发帖</button></form></div>
{posts_html}
</div></body></html>"""

    # ---------- 路由 ----------
    def do_GET(self) -> None:
        ok, user = self.check_auth()
        if not ok:
            self.do_AUTHHEAD()
            return
        path = self.parse_path()
        try:
            if path in ("/", "/index.html"):
                self.send_html(self.render_page(user))
                log_action(user, "PAGE", path, 200)
                return
            if path == "/api/posts":
                db = read_db()
                self.send_json({"posts": sorted(db["posts"], key=lambda p: p["id"], reverse=True)})
                log_action(user, "LIST", path, 200)
                return
            if path.startswith("/api/posts/"):
                pid = path.rstrip("/").split("/")[-1]
                post = next((p for p in read_db()["posts"] if str(p["id"]) == pid), None)
                if post:
                    self.send_json(post)
                else:
                    self.send_json({"error": "not found"}, 404)
                return
            self.send_json({"error": "not found"}, 404)
        except Exception as e:
            self.send_json({"error": str(e)}, 500)

    def do_POST(self) -> None:
        ok, user = self.check_auth()
        if not ok:
            self.do_AUTHHEAD()
            return
        path = self.parse_path()
        try:
            # 支持表单与 JSON 两种提交
            ctype = self.headers.get("Content-Type", "")
            if "application/json" in ctype:
                data = self.read_json_body()
            else:
                raw = self.rfile.read(int(self.headers.get("Content-Length", 0))).decode("utf-8")
                data = {k: v[0] for k, v in urllib.parse.parse_qs(raw, keep_blank_values=True).items()}

            if path == "/api/posts":
                title = str(data.get("title", "")).strip()
                content = str(data.get("content", "")).strip()
                if not title or not content:
                    self.send_json({"error": "标题和正文不能为空"}, 400)
                    return
                db = read_db()
                post = {
                    "id": db["next_id"],
                    "title": title,
                    "content": content,
                    "author": user,
                    "author_cn": DISPLAY_NAMES.get(user, user),
                    "time": datetime.now().isoformat(timespec="seconds"),
                    "replies": [],
                }
                db["next_id"] += 1
                db["posts"].append(post)
                write_db(db)
                log_action(user, "POST", f"#{post['id']} {title}", 200)
                self.send_json({"status": "success", "post": post})
                return

            if path.startswith("/api/posts/") and path.endswith("/reply"):
                pid = path[len("/api/posts/"):-len("/reply")]
                content = str(data.get("content", "")).strip()
                if not content:
                    self.send_json({"error": "回复内容不能为空"}, 400)
                    return
                db = read_db()
                post = next((p for p in db["posts"] if str(p["id"]) == pid), None)
                if not post:
                    self.send_json({"error": "not found"}, 404)
                    return
                post.setdefault("replies", []).append({
                    "author": user,
                    "author_cn": DISPLAY_NAMES.get(user, user),
                    "content": content,
                    "time": datetime.now().isoformat(timespec="seconds"),
                })
                write_db(db)
                log_action(user, "REPLY", f"#{pid}", 200)
                self.send_json({"status": "success", "post": post})
                return

            self.send_json({"error": "not found"}, 404)
        except Exception as e:
            self.send_json({"error": str(e)}, 500)

    def log_message(self, fmt, *args):
        # 静默默认访问日志，操作记入 access.log
        pass


def main() -> None:
    init_data()
    write_pid()
    with http.server.ThreadingHTTPServer(("", PORT), BBSHandler) as httpd:
        print("=" * 60)
        print("🐉 龙族 BBS 论坛服务器")
        print("=" * 60)
        print(f"📍 本地/内网: http://localhost:{PORT}{BASE_PATH}/")
        if BASE_PATH:
            print(f"🌐 公网挂载: https://weworkwos.tailf2b74d.ts.net{BASE_PATH}/ （Funnel --set-path={BASE_PATH}/）")
        print(f"📁 数据目录: {DATA_DIR}")
        print(f"👥 账号来源: hub/sharing_server.py USERS（共 {len(USERS)} 人，与 Hub 相同）")
        print(f"✅ 功能: 登录 / 看帖 / 发帖 / 回帖")
        print("=" * 60)
        httpd.serve_forever()


if __name__ == "__main__":
    main()
