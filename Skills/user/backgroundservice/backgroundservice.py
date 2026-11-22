#!/usr/bin/env python3
"""
龙竹后台监控服务 - backgroundservice.py
-----------------------------------------
周期性检查以下服务状态，并通过 HTTP API 暴露给前台 dashboard.html：
  1. 163 邮件 (IMAP) - 未读邮件数 + 最新邮件
  2. BBS 服务 (longshuizhubbs @ 100.74.50.4)
  3. 龙族共享知识库 (weworkwos @ 100.86.236.50:3001)
  4. Tailscale 设备在线状态

启动：python backgroundservice.py [--port 8765]
前台：访问 http://localhost:8765/
"""

import argparse
import imaplib
import json
import logging
import os
import sys
import io
import threading
import time
import urllib.request
import urllib.error
import subprocess
from datetime import datetime, timezone
from email.header import decode_header
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

# ---------- 编码修复 ----------
if hasattr(sys.stdout, "buffer"):
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "buffer"):
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding="utf-8", errors="replace")

# ---------- 日志 ----------
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.StreamHandler(sys.stdout),
    ],
)
log = logging.getLogger("bgservice")

# ---------- 配置 ----------
CONF_DIR = Path.home() / ".workbuddy"
MAIL163_CONF = CONF_DIR / "mail163.conf"

# BBS & 龙族共享库
BBS_URL = "http://100.74.50.4:3000"
DRAGON_HUB_INTERNAL = "http://127.0.0.1:3001"
DRAGON_HUB_PUBLIC = "https://weworkwos.tailf2b74d.ts.net/"

# 检查间隔（秒）
CHECK_INTERVAL_MAIL = 3600       # 邮件：1小时
CHECK_INTERVAL_SERVICES = 3600    # 服务状态：1小时
CHECK_INTERVAL_TAILSCALE = 3600   # Tailscale 设备：1小时

# ---------- 状态存储（线程安全）----------
_lock = threading.RLock()
_state = {
    "started_at": datetime.now().isoformat(),
    "mail": {
        "status": "unknown",      # ok / error / disabled
        "unread_count": 0,
        "latest_mails": [],       # [{from, subject, date, uid}]
        "last_check": None,
        "error": None,
    },
    "bbs": {
        "status": "unknown",      # online / offline / error
        "url": BBS_URL,
        "response_ms": None,
        "last_check": None,
        "error": None,
    },
    "dragon_hub": {
        "status": "unknown",
        "url_internal": DRAGON_HUB_INTERNAL,
        "url_public": DRAGON_HUB_PUBLIC,
        "response_ms": None,
        "last_check": None,
        "error": None,
    },
    "tailscale": {
        "status": "unknown",
        "devices": [],            # [{name, ip, online, last_seen}]
        "last_check": None,
        "error": None,
    },
    "logs": [],                   # 最近 100 条事件日志
}

MAX_LOGS = 100


def _append_log(level: str, msg: str):
    entry = {
        "time": datetime.now().strftime("%H:%M:%S"),
        "level": level,
        "msg": msg,
    }
    with _lock:
        _state["logs"].append(entry)
        if len(_state["logs"]) > MAX_LOGS:
            _state["logs"] = _state["logs"][-MAX_LOGS:]


def _now_iso():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


# ============================================================
# 检查函数
# ============================================================

def check_http(url: str, timeout: int = 8):
    """返回 (ok: bool, ms: int, error: str)"""
    start = time.time()
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "DragonBgService/1.0"})
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            resp.read(512)
        ms = int((time.time() - start) * 1000)
        return True, ms, None
    except urllib.error.HTTPError as e:
        ms = int((time.time() - start) * 1000)
        # HTTP error but server is reachable
        if e.code < 500:
            return True, ms, f"HTTP {e.code}"
        return False, ms, f"HTTP {e.code} {e.reason}"
    except Exception as e:
        ms = int((time.time() - start) * 1000)
        return False, ms, str(e)


def decode_str(s):
    if s is None:
        return ""
    parts = decode_header(s)
    result = []
    for data, charset in parts:
        if isinstance(data, bytes):
            result.append(data.decode(charset or "utf-8", errors="replace"))
        else:
            result.append(data)
    return "".join(result)


def check_mail163():
    """检查 163 邮件未读数和最新邮件"""
    conf = {}
    if MAIL163_CONF.exists():
        with open(MAIL163_CONF, "r", encoding="utf-8") as f:
            conf = json.load(f)

    email_addr = os.environ.get("MAIL163_EMAIL") or conf.get("email")
    auth_code = os.environ.get("MAIL163_AUTH_CODE") or conf.get("auth_code")

    if not email_addr or not auth_code:
        with _lock:
            _state["mail"]["status"] = "disabled"
            _state["mail"]["error"] = "未配置 163 邮箱（mail163.conf 不存在或缺少 email/auth_code）"
            _state["mail"]["last_check"] = _now_iso()
        _append_log("WARN", "邮件检查已跳过：未配置凭证")
        return

    try:
        IMAP_ID_FIELDS = (
            "name", "WorkBuddy BgService",
            "version", "1.0",
            "vendor", "WorkBuddy",
            "support-email", "idea2realsoft@gmail.com",
        )
        # 163 邮箱要求 IMAP ID 在 NONAUTH 状态（login 之前）发送，强制设置（不检查是否已存在）
        imaplib.Commands["ID"] = ("NONAUTH",)

        with imaplib.IMAP4_SSL("imap.163.com", 993) as conn:
            payload = '("' + '" "'.join(IMAP_ID_FIELDS) + '")'
            try:
                typ, data = conn._simple_command("ID", payload)
                conn._untagged_response(typ, data, "ID")
            except Exception:
                pass

            conn.login(email_addr, auth_code)
            typ_sel, data_sel = conn.select("INBOX")
            if typ_sel != "OK":
                raise imaplib.IMAP4.error(
                    data_sel[0].decode("utf-8", errors="replace") if data_sel and data_sel[0] else "SELECT INBOX failed"
                )
            # 未读数
            typ, data = conn.search(None, "UNSEEN")
            unread_uids = data[0].split() if data and data[0] else []
            unread_count = len(unread_uids)

            # 最新 5 封（不管已读未读）
            typ2, data2 = conn.search(None, "ALL")
            all_uids = data2[0].split() if data2 and data2[0] else []
            latest_uids = all_uids[-5:][::-1]  # 最新的 5 封

            latest_mails = []
            for uid in latest_uids:
                typ3, msg_data = conn.fetch(uid, "(ENVELOPE)")
                if typ3 != "OK" or not msg_data:
                    continue
                raw = msg_data[0]
                if isinstance(raw, bytes):
                    raw = raw.decode("utf-8", errors="replace")
                # 简单解析 ENVELOPE 中的 subject
                try:
                    # 尝试获取头部
                    typ4, hdr_data = conn.fetch(uid, "(BODY[HEADER.FIELDS (FROM SUBJECT DATE)])")
                    if typ4 == "OK" and hdr_data and hdr_data[0]:
                        hdr_raw = hdr_data[0][1] if isinstance(hdr_data[0], tuple) else hdr_data[0]
                        if isinstance(hdr_raw, bytes):
                            hdr_raw = hdr_raw.decode("utf-8", errors="replace")
                        lines = hdr_raw.strip().splitlines()
                        mail_info = {"uid": uid.decode(), "from": "", "subject": "", "date": ""}
                        for line in lines:
                            if line.lower().startswith("from:"):
                                mail_info["from"] = decode_str(line[5:].strip())[:60]
                            elif line.lower().startswith("subject:"):
                                mail_info["subject"] = decode_str(line[8:].strip())[:80]
                            elif line.lower().startswith("date:"):
                                mail_info["date"] = line[5:].strip()[:30]
                        latest_mails.append(mail_info)
                except Exception:
                    pass

        with _lock:
            _state["mail"]["status"] = "ok"
            _state["mail"]["unread_count"] = unread_count
            _state["mail"]["latest_mails"] = latest_mails
            _state["mail"]["last_check"] = _now_iso()
            _state["mail"]["error"] = None

        _append_log("INFO", f"邮件检查完成：{unread_count} 封未读，共 {len(all_uids)} 封")

    except imaplib.IMAP4.error as e:
        msg = str(e)
        with _lock:
            _state["mail"]["status"] = "error"
            _state["mail"]["error"] = f"IMAP 错误：{msg}"
            _state["mail"]["last_check"] = _now_iso()
        _append_log("ERROR", f"邮件检查失败：{msg}")
    except Exception as e:
        with _lock:
            _state["mail"]["status"] = "error"
            _state["mail"]["error"] = str(e)
            _state["mail"]["last_check"] = _now_iso()
        _append_log("ERROR", f"邮件检查异常：{e}")


def check_bbs():
    """检查 BBS 是否在线"""
    ok, ms, err = check_http(BBS_URL, timeout=6)
    with _lock:
        _state["bbs"]["status"] = "online" if ok else "offline"
        _state["bbs"]["response_ms"] = ms
        _state["bbs"]["last_check"] = _now_iso()
        _state["bbs"]["error"] = err
    status = "在线" if ok else f"离线（{err}）"
    _append_log("INFO" if ok else "WARN", f"BBS 状态：{status}，响应 {ms}ms")


def check_dragon_hub():
    """检查龙族共享知识库"""
    # 优先检查内网
    ok, ms, err = check_http(DRAGON_HUB_INTERNAL, timeout=6)
    if ok:
        with _lock:
            _state["dragon_hub"]["status"] = "online"
            _state["dragon_hub"]["response_ms"] = ms
            _state["dragon_hub"]["last_check"] = _now_iso()
            _state["dragon_hub"]["error"] = None
        _append_log("INFO", f"龙族共享库在线（内网），响应 {ms}ms")
        return
    # 回退公网检查
    ok2, ms2, err2 = check_http(DRAGON_HUB_PUBLIC, timeout=10)
    with _lock:
        _state["dragon_hub"]["status"] = "online_public" if ok2 else "offline"
        _state["dragon_hub"]["response_ms"] = ms2
        _state["dragon_hub"]["last_check"] = _now_iso()
        _state["dragon_hub"]["error"] = err2 if not ok2 else f"内网不通({err})，外网可达"
    label = "在线（仅外网）" if ok2 else f"离线（内网:{err}，外网:{err2}）"
    _append_log("WARN" if not ok2 else "INFO", f"龙族共享库：{label}")


def check_tailscale():
    """检查 Tailscale 设备状态"""
    known_devices = [
        {"name": "weworkwos",       "ip": "100.86.236.50",  "label": "龙竹 荣耀PC"},
        {"name": "lenovoyogapc",    "ip": "100.114.95.70",  "label": "师父 联想Yoga"},
        {"name": "longshuizhubbs",  "ip": "100.74.50.4",    "label": "龙水珠 BBS"},
        {"name": "longmuxin",       "ip": "100.117.247.75", "label": "龙木心"},
        {"name": "longshiyi",       "ip": "100.69.21.5",    "label": "龙十一"},
        {"name": "longtudou",       "ip": "100.116.155.27", "label": "龙土豆"},
        {"name": "radxa-dragon-q6a","ip": "100.92.193.86",  "label": "Radxa"},
    ]

    # 尝试通过 tailscale status --json 获取
    devices_info = []
    tailscale_ok = False
    try:
        result = subprocess.run(
            ["tailscale", "status", "--json"],
            capture_output=True, text=True, timeout=10, encoding="utf-8"
        )
        if result.returncode == 0 and result.stdout.strip():
            data = json.loads(result.stdout)
            peers = data.get("Peer", {})
            self_node = data.get("Self", {})
            online_ips = set()
            # 自身
            if self_node:
                online_ips.add(self_node.get("TailscaleIPs", [""])[0])
            # 对等节点
            for k, v in peers.items():
                if v.get("Online"):
                    ips = v.get("TailscaleIPs", [])
                    if ips:
                        online_ips.add(ips[0])
            for d in known_devices:
                online = d["ip"] in online_ips
                devices_info.append({**d, "online": online})
            tailscale_ok = True
    except FileNotFoundError:
        _append_log("WARN", "tailscale 命令未找到，改用 ping 检测")
    except Exception as e:
        _append_log("WARN", f"tailscale status 失败：{e}，改用 ping")

    if not tailscale_ok:
        # 回退：ping 每个设备
        for d in known_devices:
            try:
                r = subprocess.run(
                    ["ping", "-n", "1", "-w", "1000", d["ip"]],
                    capture_output=True, timeout=5
                )
                online = r.returncode == 0
            except Exception:
                online = False
            devices_info.append({**d, "online": online})

    online_count = sum(1 for d in devices_info if d.get("online"))
    with _lock:
        _state["tailscale"]["status"] = "ok" if tailscale_ok else "ping_only"
        _state["tailscale"]["devices"] = devices_info
        _state["tailscale"]["last_check"] = _now_iso()
        _state["tailscale"]["error"] = None
    _append_log("INFO", f"Tailscale 设备检查：{online_count}/{len(devices_info)} 在线")


# ============================================================
# 后台调度线程
# ============================================================

def _run_safely(fn, name):
    try:
        fn()
    except Exception as e:
        _append_log("ERROR", f"{name} 执行异常：{e}")
        log.exception(f"{name} 异常")


def scheduler_mail():
    """邮件检查调度"""
    log.info("邮件检查线程启动")
    while True:
        _run_safely(check_mail163, "邮件检查")
        time.sleep(CHECK_INTERVAL_MAIL)


def scheduler_services():
    """服务状态检查调度"""
    log.info("服务状态检查线程启动")
    while True:
        _run_safely(check_bbs, "BBS 检查")
        _run_safely(check_dragon_hub, "龙族共享库检查")
        time.sleep(CHECK_INTERVAL_SERVICES)


def scheduler_tailscale():
    """Tailscale 检查调度"""
    log.info("Tailscale 检查线程启动")
    while True:
        _run_safely(check_tailscale, "Tailscale 检查")
        time.sleep(CHECK_INTERVAL_TAILSCALE)


# ============================================================
# HTTP API 服务
# ============================================================

DASHBOARD_HTML = ""  # 将在 main() 中注入


class APIHandler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        pass  # 静默 HTTP 日志，不污染控制台

    def _send_json(self, data, status=200):
        body = json.dumps(data, ensure_ascii=False, indent=2).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        self.wfile.write(body)

    def _send_html(self, html: str, status=200):
        body = html.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        path = self.path.split("?")[0]

        if path == "/" or path == "/dashboard":
            self._send_html(DASHBOARD_HTML)

        elif path == "/api/status":
            with _lock:
                self._send_json(_state)

        elif path == "/api/mail":
            with _lock:
                self._send_json(_state["mail"])

        elif path == "/api/bbs":
            with _lock:
                self._send_json(_state["bbs"])

        elif path == "/api/dragon_hub":
            with _lock:
                self._send_json(_state["dragon_hub"])

        elif path == "/api/tailscale":
            with _lock:
                self._send_json(_state["tailscale"])

        elif path == "/api/logs":
            with _lock:
                self._send_json(_state["logs"])

        elif path == "/api/refresh":
            # 触发立即刷新（异步）
            threading.Thread(target=lambda: (
                _run_safely(check_bbs, "BBS"),
                _run_safely(check_dragon_hub, "龙族库"),
                _run_safely(check_tailscale, "Tailscale"),
                _run_safely(check_mail163, "邮件"),
            ), daemon=True).start()
            self._send_json({"ok": True, "msg": "刷新任务已触发"})

        else:
            self._send_json({"error": "Not Found"}, 404)

    def do_OPTIONS(self):
        self.send_response(200)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, OPTIONS")
        self.end_headers()


# ============================================================
# 前台 Dashboard HTML（内嵌）
# ============================================================

DASHBOARD_HTML_TEMPLATE = r"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>龙竹后台监控仪表盘</title>
<style>
  :root {
    --bg: #0f1117;
    --card: #1a1d2e;
    --border: #2a2d3e;
    --accent: #6c63ff;
    --green: #4caf50;
    --red: #f44336;
    --yellow: #ff9800;
    --blue: #2196f3;
    --text: #e0e0e0;
    --text2: #999;
    --font: 'Segoe UI', system-ui, sans-serif;
  }
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body { background: var(--bg); color: var(--text); font-family: var(--font); min-height: 100vh; }
  header {
    background: linear-gradient(135deg, #1a1d2e 0%, #2d2055 100%);
    padding: 18px 28px;
    display: flex; align-items: center; justify-content: space-between;
    border-bottom: 1px solid var(--border);
  }
  header h1 { font-size: 1.25rem; font-weight: 700; color: #c9b8ff; }
  header .subtitle { font-size: 0.8rem; color: var(--text2); margin-top: 2px; }
  .refresh-btn {
    background: var(--accent); color: #fff; border: none;
    padding: 8px 20px; border-radius: 20px; cursor: pointer;
    font-size: 0.85rem; transition: opacity .2s;
  }
  .refresh-btn:hover { opacity: 0.85; }
  .refresh-btn:disabled { opacity: 0.5; cursor: not-allowed; }
  main { padding: 24px; max-width: 1200px; margin: 0 auto; }
  .grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(300px, 1fr)); gap: 20px; }
  .card {
    background: var(--card); border: 1px solid var(--border);
    border-radius: 12px; padding: 20px;
    transition: border-color .3s;
  }
  .card.online { border-left: 3px solid var(--green); }
  .card.offline { border-left: 3px solid var(--red); }
  .card.warn { border-left: 3px solid var(--yellow); }
  .card.unknown { border-left: 3px solid #555; }
  .card-header { display: flex; align-items: center; gap: 10px; margin-bottom: 14px; }
  .card-icon { font-size: 1.5rem; }
  .card-title { font-size: 1rem; font-weight: 600; }
  .card-status { margin-left: auto; font-size: 0.78rem; padding: 3px 10px; border-radius: 12px; }
  .status-online { background: rgba(76,175,80,.2); color: var(--green); }
  .status-offline { background: rgba(244,67,54,.2); color: var(--red); }
  .status-warn { background: rgba(255,152,0,.2); color: var(--yellow); }
  .status-unknown { background: rgba(100,100,100,.2); color: #aaa; }
  .stat-row { display: flex; justify-content: space-between; margin: 6px 0; font-size: 0.85rem; }
  .stat-label { color: var(--text2); }
  .stat-value { font-weight: 600; }
  .mail-list { margin-top: 10px; }
  .mail-item {
    background: rgba(255,255,255,.04); border-radius: 8px;
    padding: 8px 12px; margin-bottom: 6px; font-size: 0.8rem;
  }
  .mail-subject { font-weight: 600; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .mail-from { color: var(--text2); font-size: 0.75rem; margin-top: 2px; }
  .device-list { margin-top: 10px; }
  .device-item {
    display: flex; align-items: center; gap: 8px;
    padding: 6px 0; border-bottom: 1px solid rgba(255,255,255,.06);
    font-size: 0.82rem;
  }
  .device-item:last-child { border-bottom: none; }
  .dot { width: 8px; height: 8px; border-radius: 50%; flex-shrink: 0; }
  .dot.online { background: var(--green); box-shadow: 0 0 6px var(--green); }
  .dot.offline { background: #555; }
  .device-ip { color: var(--text2); font-size: 0.75rem; margin-left: auto; }
  .log-panel { margin-top: 24px; }
  .log-panel h2 { font-size: 0.95rem; color: var(--text2); margin-bottom: 12px; }
  .log-box {
    background: #0a0b14; border: 1px solid var(--border);
    border-radius: 8px; padding: 14px; height: 220px;
    overflow-y: auto; font-family: 'Consolas', monospace; font-size: 0.8rem;
    line-height: 1.6;
  }
  .log-entry { display: flex; gap: 12px; margin-bottom: 2px; }
  .log-time { color: #5a6070; flex-shrink: 0; }
  .log-INFO { color: #7dd3fc; }
  .log-WARN { color: var(--yellow); }
  .log-ERROR { color: var(--red); }
  .unread-badge {
    display: inline-block; background: var(--red);
    color: #fff; font-size: 0.72rem; font-weight: 700;
    border-radius: 10px; padding: 2px 7px; margin-left: 6px;
  }
  .footer { text-align: center; color: var(--text2); font-size: 0.75rem; margin-top: 32px; padding-bottom: 24px; }
  .last-updated { font-size: 0.75rem; color: var(--text2); margin-top: 8px; }
  .ms-badge { font-size: 0.75rem; color: var(--blue); }
  @keyframes spin { to { transform: rotate(360deg); } }
  .spinning { animation: spin .7s linear infinite; display: inline-block; }
</style>
</head>
<body>
<header>
  <div>
    <h1>🐉 龙竹后台监控仪表盘</h1>
    <div class="subtitle" id="started-at">后台服务启动中...</div>
  </div>
  <button class="refresh-btn" id="refresh-btn" onclick="triggerRefresh()">⟳ 立即刷新</button>
</header>
<main>
  <div class="grid">
    <!-- 邮件 -->
    <div class="card unknown" id="card-mail">
      <div class="card-header">
        <span class="card-icon">📬</span>
        <div>
          <div class="card-title">163 邮件</div>
          <div class="last-updated" id="mail-updated">检查中...</div>
        </div>
        <span class="card-status status-unknown" id="mail-status-badge">---</span>
      </div>
      <div class="stat-row">
        <span class="stat-label">未读邮件</span>
        <span class="stat-value" id="mail-unread">-</span>
      </div>
      <div id="mail-error" style="color:#f44336;font-size:0.8rem;margin-top:6px;display:none"></div>
      <div class="mail-list" id="mail-list"></div>
    </div>

    <!-- BBS -->
    <div class="card unknown" id="card-bbs">
      <div class="card-header">
        <span class="card-icon">💬</span>
        <div>
          <div class="card-title">BBS 论坛</div>
          <div class="last-updated" id="bbs-updated">检查中...</div>
        </div>
        <span class="card-status status-unknown" id="bbs-status-badge">---</span>
      </div>
      <div class="stat-row">
        <span class="stat-label">地址</span>
        <span class="stat-value" style="font-size:0.78rem">longshuizhubbs</span>
      </div>
      <div class="stat-row">
        <span class="stat-label">响应时间</span>
        <span class="stat-value ms-badge" id="bbs-ms">-</span>
      </div>
      <div id="bbs-error" style="color:#f44336;font-size:0.8rem;margin-top:6px;display:none"></div>
    </div>

    <!-- 龙族共享库 -->
    <div class="card unknown" id="card-hub">
      <div class="card-header">
        <span class="card-icon">📚</span>
        <div>
          <div class="card-title">龙族共享知识库</div>
          <div class="last-updated" id="hub-updated">检查中...</div>
        </div>
        <span class="card-status status-unknown" id="hub-status-badge">---</span>
      </div>
      <div class="stat-row">
        <span class="stat-label">内网</span>
        <span class="stat-value" style="font-size:0.78rem">100.86.236.50:3001</span>
      </div>
      <div class="stat-row">
        <span class="stat-label">外网</span>
        <span class="stat-value" style="font-size:0.78rem">
          <a href="https://weworkwos.tailf2b74d.ts.net/" target="_blank" style="color:#6c63ff;text-decoration:none">
            weworkwos.tailf2b74d.ts.net
          </a>
        </span>
      </div>
      <div class="stat-row">
        <span class="stat-label">响应时间</span>
        <span class="stat-value ms-badge" id="hub-ms">-</span>
      </div>
      <div id="hub-error" style="color:#ff9800;font-size:0.8rem;margin-top:6px;display:none"></div>
    </div>

    <!-- Tailscale -->
    <div class="card unknown" id="card-tailscale">
      <div class="card-header">
        <span class="card-icon">🔗</span>
        <div>
          <div class="card-title">Tailscale 网络</div>
          <div class="last-updated" id="ts-updated">检查中...</div>
        </div>
        <span class="card-status status-unknown" id="ts-status-badge">---</span>
      </div>
      <div class="device-list" id="device-list">
        <div style="color:#666;font-size:0.85rem">加载中...</div>
      </div>
    </div>
  </div>

  <!-- 日志 -->
  <div class="log-panel">
    <h2>📋 运行日志（最近 100 条）</h2>
    <div class="log-box" id="log-box">
      <div style="color:#444">等待数据...</div>
    </div>
  </div>
</main>
<div class="footer">
  龙竹后台监控 · 轮询间隔 1h · 后端 Python backgroundservice.py
</div>

<script>
const POLL_INTERVAL = 3600000;
let lastLogCount = 0;

function statusClass(status) {
  if (!status || status === 'unknown') return 'unknown';
  if (['online', 'online_public', 'ok'].includes(status)) return 'online';
  if (['offline', 'error'].includes(status)) return 'offline';
  if (['disabled', 'ping_only', 'warn'].includes(status)) return 'warn';
  return 'unknown';
}

function statusLabel(status) {
  const map = {
    online: '在线', offline: '离线', ok: '正常', error: '错误',
    disabled: '未配置', unknown: '未知', online_public: '仅外网',
    ping_only: '基础检测', warn: '警告'
  };
  return map[status] || status;
}

function updateCard(cardId, sc) {
  const card = document.getElementById(cardId);
  card.className = 'card ' + sc;
}

function updateBadge(badgeId, status) {
  const badge = document.getElementById(badgeId);
  const sc = statusClass(status);
  badge.className = 'card-status status-' + sc;
  badge.textContent = statusLabel(status);
}

function showError(elId, msg) {
  const el = document.getElementById(elId);
  if (msg) { el.textContent = '⚠ ' + msg; el.style.display = 'block'; }
  else { el.style.display = 'none'; }
}

function renderMail(data) {
  const sc = statusClass(data.status);
  updateCard('card-mail', sc);
  updateBadge('mail-status-badge', data.status);
  document.getElementById('mail-updated').textContent = data.last_check ? '更新于 ' + data.last_check : '';

  const unread = data.unread_count || 0;
  const unreadEl = document.getElementById('mail-unread');
  unreadEl.innerHTML = unread > 0
    ? unread + ' <span class="unread-badge">' + unread + '</span>'
    : '0';

  showError('mail-error', data.status === 'disabled' ? data.error : (data.error || ''));

  const listEl = document.getElementById('mail-list');
  const mails = data.latest_mails || [];
  listEl.innerHTML = mails.length === 0 ? '' : mails.map(m => `
    <div class="mail-item">
      <div class="mail-subject">${escHtml(m.subject || '(无主题)')}</div>
      <div class="mail-from">📮 ${escHtml(m.from || '')} &nbsp; ${escHtml(m.date || '')}</div>
    </div>`).join('');
}

function renderBBS(data) {
  const sc = statusClass(data.status);
  updateCard('card-bbs', sc);
  updateBadge('bbs-status-badge', data.status);
  document.getElementById('bbs-updated').textContent = data.last_check ? '更新于 ' + data.last_check : '';
  document.getElementById('bbs-ms').textContent = data.response_ms != null ? data.response_ms + ' ms' : '-';
  showError('bbs-error', data.error && data.status !== 'online' ? data.error : '');
}

function renderHub(data) {
  let sc = statusClass(data.status);
  updateCard('card-hub', sc);
  updateBadge('hub-status-badge', data.status);
  document.getElementById('hub-updated').textContent = data.last_check ? '更新于 ' + data.last_check : '';
  document.getElementById('hub-ms').textContent = data.response_ms != null ? data.response_ms + ' ms' : '-';
  showError('hub-error', data.error || '');
}

function renderTailscale(data) {
  const devices = data.devices || [];
  const online = devices.filter(d => d.online).length;
  const sc = online > 0 ? 'online' : 'offline';
  updateCard('card-tailscale', sc);
  const badge = document.getElementById('ts-status-badge');
  badge.className = 'card-status status-' + sc;
  badge.textContent = online + '/' + devices.length + ' 在线';
  document.getElementById('ts-updated').textContent = data.last_check ? '更新于 ' + data.last_check : '';

  const listEl = document.getElementById('device-list');
  listEl.innerHTML = devices.map(d => `
    <div class="device-item">
      <span class="dot ${d.online ? 'online' : 'offline'}"></span>
      <span>${escHtml(d.label || d.name)}</span>
      <span class="device-ip">${escHtml(d.ip)}</span>
    </div>`).join('');
}

function renderLogs(logs) {
  if (logs.length === lastLogCount) return;
  lastLogCount = logs.length;
  const box = document.getElementById('log-box');
  box.innerHTML = [...logs].reverse().map(l => `
    <div class="log-entry">
      <span class="log-time">${escHtml(l.time)}</span>
      <span class="log-${l.level}">[${l.level}] ${escHtml(l.msg)}</span>
    </div>`).join('');
}

function escHtml(s) {
  return String(s || '').replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;');
}

async function fetchStatus() {
  try {
    const res = await fetch('/api/status');
    if (!res.ok) return;
    const data = await res.json();
    document.getElementById('started-at').textContent = '后台启动于 ' + (data.started_at || '');
    renderMail(data.mail || {});
    renderBBS(data.bbs || {});
    renderHub(data.dragon_hub || {});
    renderTailscale(data.tailscale || {});
    renderLogs(data.logs || []);
  } catch(e) {
    console.warn('fetch failed', e);
  }
}

async function triggerRefresh() {
  const btn = document.getElementById('refresh-btn');
  btn.disabled = true;
  btn.innerHTML = '<span class="spinning">⟳</span> 刷新中...';
  try {
    await fetch('/api/refresh');
    await new Promise(r => setTimeout(r, 2000));
    await fetchStatus();
  } finally {
    btn.disabled = false;
    btn.innerHTML = '⟳ 立即刷新';
  }
}

// 初始加载 + 轮询
fetchStatus();
setInterval(fetchStatus, POLL_INTERVAL);
</script>
</body>
</html>"""


# ============================================================
# 主函数
# ============================================================

def main():
    global DASHBOARD_HTML
    DASHBOARD_HTML = DASHBOARD_HTML_TEMPLATE

    parser = argparse.ArgumentParser(description="龙竹后台监控服务")
    parser.add_argument("--port", type=int, default=8765, help="HTTP 服务端口（默认 8765）")
    parser.add_argument("--mail-email", help="163 邮箱地址（可选，覆盖配置文件）")
    parser.add_argument("--mail-auth-code", help="163 邮箱授权码（可选，覆盖配置文件）")
    args = parser.parse_args()

    if args.mail_email:
        os.environ["MAIL163_EMAIL"] = args.mail_email
    if args.mail_auth_code:
        os.environ["MAIL163_AUTH_CODE"] = args.mail_auth_code

    log.info("=" * 55)
    log.info("🐉 龙竹后台监控服务启动")
    log.info(f"   仪表盘地址：http://localhost:{args.port}/")
    log.info(f"   API 端点：  http://localhost:{args.port}/api/status")
    log.info("=" * 55)

    _append_log("INFO", f"服务启动，端口 {args.port}")

    # 启动后台线程
    threading.Thread(target=scheduler_mail, daemon=True).start()
    threading.Thread(target=scheduler_services, daemon=True).start()
    threading.Thread(target=scheduler_tailscale, daemon=True).start()

    # 立即执行一次
    threading.Thread(
        target=lambda: (
            _run_safely(check_bbs, "BBS"),
            _run_safely(check_dragon_hub, "龙族库"),
            _run_safely(check_tailscale, "Tailscale"),
            _run_safely(check_mail163, "邮件"),
        ),
        daemon=True
    ).start()

    # 启动 HTTP 服务
    server = HTTPServer(("0.0.0.0", args.port), APIHandler)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        log.info("服务已停止")
        server.server_close()


if __name__ == "__main__":
    main()
