#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
dragonserver 健康检查脚本
探测龙竹节点上四大服务的端口与 HTTP 响应：
  - Hub 共享库      3001  HTTP  期望 401（需 Basic Auth）
  - FTP 服务器       21   TCP   期望可连（220 欢迎）
  - 广播镜像 Web     80   HTTP  期望 200
  - 监控面板 WebUI 8080  HTTP  期望 200

用法：
  python check_health.py --host 100.86.236.50        # 远程（默认龙竹节点 Tailscale IP）
  python check_health.py --host localhost             # 节点本机自检
  python check_health.py --host 100.86.236.50 -o h.json
  python check_health.py --host 100.86.236.50 --json  # 仅 JSON 输出

依赖：仅标准库（socket / urllib / ssl / json / argparse）。
"""
from __future__ import print_function

import sys
import json
import socket
import argparse
import urllib.request
import urllib.error

# 若标准输出不支持 UTF-8（Windows 控制台），强制重配置
if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

DEFAULT_HOST = "100.86.236.50"  # 龙竹节点 Tailscale IP

SERVICES = [
    {"name": "Hub 共享库",      "port": 3001, "proto": "http", "path": "/",   "expect": 401},
    {"name": "FTP 服务器",      "port": 21,   "proto": "ftp",  "path": None,  "expect": "open"},
    {"name": "广播镜像 Web",    "port": 80,   "proto": "http", "path": "/",   "expect": 200},
    {"name": "监控面板 WebUI",  "port": 8080, "proto": "http", "path": "/",   "expect": 200},
]

TIMEOUT = 5


def _tcp_connect(host, port, timeout=TIMEOUT):
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.settimeout(timeout)
    try:
        s.connect((host, port))
        return True, None
    except Exception as ex:
        return False, str(ex)
    finally:
        try:
            s.close()
        except Exception:
            pass


def check_http(host, port, path, timeout=TIMEOUT):
    """返回 (ok, code_or_none, err_or_none)。ok=True 表示拿到 HTTP 响应（含 4xx/5xx）。"""
    url = "http://%s:%d%s" % (host, port, path or "/")
    # 禁用代理，避免本机系统代理误报本地端口 502（等价于 curl --noproxy '*'）
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    try:
        req = urllib.request.Request(url, method="GET")
        resp = opener.open(req, timeout=timeout)
        return True, resp.status, None
    except urllib.error.HTTPError as ex:
        return True, ex.code, None  # 拿到响应（如 401）也算服务在线
    except Exception as ex:
        return False, None, str(ex)


def check_ftp(host, port, timeout=TIMEOUT):
    """FTP 仅做 TCP 连接并读欢迎码，期望 220。"""
    ok, err = _tcp_connect(host, port, timeout)
    if not ok:
        return False, None, err
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.settimeout(timeout)
    try:
        s.connect((host, port))
        banner = s.recv(120).decode("utf-8", errors="replace").strip()
        return True, banner, None
    except Exception as ex:
        return True, None, "connect-ok but %s" % ex
    finally:
        try:
            s.close()
        except Exception:
            pass


def evaluate(svc, host):
    name, port, proto = svc["name"], svc["port"], svc["proto"]
    if proto == "http":
        ok, code, err = check_http(host, port, svc["path"])
        if not ok:
            return {"name": name, "port": port, "status": "DOWN", "detail": err or "no response"}
        expect = svc["expect"]
        status = "OK" if code == expect else "WARN"
        detail = "HTTP %s (期望 %s)" % (code, expect)
        return {"name": name, "port": port, "status": status, "detail": detail}
    elif proto == "ftp":
        ok, banner, err = check_ftp(host, port)
        if not ok:
            return {"name": name, "port": port, "status": "DOWN", "detail": err or "no response"}
        status = "OK" if banner and "220" in banner else "WARN"
        detail = (banner or "connected")[:60]
        return {"name": name, "port": port, "status": status, "detail": detail}
    return {"name": name, "port": port, "status": "UNKNOWN", "detail": "unsupported proto"}


def main():
    ap = argparse.ArgumentParser(description="dragonserver 健康检查")
    ap.add_argument("--host", default=DEFAULT_HOST, help="目标主机（默认 %s）" % DEFAULT_HOST)
    ap.add_argument("-o", "--output", help="输出 JSON 文件路径")
    ap.add_argument("--json", action="store_true", help="仅输出 JSON，不打印表格")
    args = ap.parse_args()

    results = [evaluate(svc, args.host) for svc in SERVICES]

    if args.output:
        with open(args.output, "w", encoding="utf-8") as f:
            json.dump({"host": args.host, "results": results}, f, ensure_ascii=False, indent=2)

    if args.json:
        print(json.dumps({"host": args.host, "results": results}, ensure_ascii=False))
        return

    line = "=" * 64
    print(line)
    print("🐉 dragonserver 健康检查  →  主机 %s" % args.host)
    print(line)
    ok_count = 0
    for r in results:
        mark = {"OK": "✅", "WARN": "⚠️ ", "DOWN": "❌", "UNKNOWN": "❓"}.get(r["status"], "?")
        print("  %s %-16s :%-6d %-5s %s" % (mark, r["name"], r["port"], r["status"], r["detail"]))
        if r["status"] == "OK":
            ok_count += 1
    print(line)
    if ok_count == len(results):
        print("结论：四路服务全部正常 ✅")
    else:
        print("结论：%d/%d 正常，存在异常，请按 SKILL.md 第八节排查" % (ok_count, len(results)))
    print(line)


if __name__ == "__main__":
    main()
