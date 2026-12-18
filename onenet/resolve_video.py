#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
在线视频站点迁移追踪器 —— onenet 版"智能跳转入口"。

每次运行：
1. 抓取已知域名池里每个域名的页面，从 og:url / canonical / 迁移公告文本
   中提取新的主域名（这是最强信号：旧域会直接把新址写进页面）。
2. 可选：查 crt.sh 证书日志，用已知品牌词补充候选（服务不稳，失败即跳过）。
3. 把所有候选做健康校验：HTTP 200 + 页面含视频站特征词，滤掉 SEO 仿冒站。
4. 按优先级择优，写回网页版与 App 内置版两份 index.html。
5. 候选池持久化到 video_domains.json，仅当内容变化时落盘。
6. 输出本次新发现的域名（供定时任务汇报）。

用法：
    python3 resolve_video.py                 # 完整追踪 + 写回
    python3 resolve_video.py --dry-run       # 只探测，不改页面、不落盘
    python3 resolve_video.py --no-ct         # 跳过 crt.sh 查询（更快）
    python3 resolve_video.py --json          # 额外输出一行 JSON 摘要
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

HERE = Path(__file__).resolve().parent
PAGES = [
    HERE / "index.html",
    HERE / "android" / "app" / "src" / "main" / "assets" / "index.html",
]
POOL_FILE = HERE / "video_domains.json"

# 初始种子：当前主域 + 历史域群 + 曾一起探测过的备选视频站
SEED_DOMAINS = [
    "www.kubb.tv", "www.yifan.tv", "www.iyf.tv", "www.yfsp.tv",
    "www.aiyifan.tv", "www.iyf.lv", "www.yfsp.lv", "www.ayysp.com",
    "www.wyav.tv", "www.akid.tv",
    "www.ikanbot.com", "www.hczsbj.com",
]
# 已确认的蹭名/无关站，不入候选池：iyf1.tv(影视岛)、iyfyy.tv。

# crt.sh 查询词（已知品牌），只作补充信号
CT_BRANDS = ["kubb.tv", "yfsp.tv", "iyf.tv", "aiyifan.tv"]

# 非主站子域前缀：提取候选时排除
CDN_PREFIXES = {
    "static", "ppt", "pptstatic", "cdn", "img", "image", "upload",
    "api", "m", "mobile", "www2", "s", "a", "b", "c", "v", "video",
}

# 站点特征词：健康校验用。
# 必须是"品牌词"而非泛词（视频/影视/在线观看）——否则 iyf1.tv(影视岛)
# 之类蹭名站会因含"影视"被误判为本尊。
BRAND_MARKERS = ["酷播", "kubb", "爱壹帆", "爱一帆", "yfsp", "iyf"]

# 从页面识别"新主域"的正则
OG_URL_RE = re.compile(
    r'<meta[^>]+(?:property|name)=["\']og:url["\'][^>]+content=["\']([^"\']+)',
    re.I,
)
CANONICAL_RE = re.compile(
    r'<link[^>]+rel=["\']canonical["\'][^>]+href=["\']([^"\']+)', re.I
)
ANNOUNCE_RE = re.compile(
    r'(?:迁移至|升级至|新网址|最新网址|新地址|备用地址|收藏新地址|网址改为)'
    r'[：:\s]*(https?://[^\s"\'<>]+|[a-zA-Z0-9-]+(?:\.[a-zA-Z0-9-]+)+)',
    re.I,
)
URL_RE = re.compile(r"(name:\s*'在线视频',\s*url:\s*')([^']*)(')")

BLOCK_HOSTS = {
    "google.com", "google-analytics.com", "googletagmanager.com",
    "googlesyndication.com", "doubleclick.net", "gstatic.com",
    "cloudflare.com", "crt.sh",
}
UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 Chrome/124.0 Safari/537.36"


def now_iso() -> str:
    return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")


def http_get(url: str, timeout: int = 12) -> tuple[str, int]:
    """返回 (正文, HTTP 状态码)；失败返回 ('', 0)。"""
    with tempfile.NamedTemporaryFile(prefix="onenet_", suffix=".html", delete=True) as tmp:
        try:
            proc = subprocess.run(
                ["curl", "-sS", "-L", "-A", UA, "-m", str(timeout),
                 "-o", tmp.name, "-w", "%{http_code}", url],
                capture_output=True, text=True, timeout=timeout + 4,
            )
            code = proc.stdout.strip()
            if code != "200":
                return "", int(code) if code.isdigit() else 0
            return Path(tmp.name).read_text(encoding="utf-8", errors="ignore"), 200
        except Exception:  # noqa: BLE001 - 任何网络异常都视为不可用
            return "", 0


def extract_host(value: str) -> str | None:
    """从 URL / 裸域名中取规范化主域（www.域 形式），失败返回 None。"""
    value = value.strip().strip("/").strip('"\'')
    if not value.startswith(("http://", "https://")):
        value = "https://" + value
    try:
        host = (urlparse(value).hostname or "").lower().rstrip(".")
    except Exception:  # noqa: BLE001
        return None
    if not host or host in BLOCK_HOSTS:
        return None
    if any(host.endswith("." + b) for b in BLOCK_HOSTS):
        return None
    parts = host.split(".")
    if len(parts) < 2:
        return None
    # 只保留注册级主域（最后两段），排除 static./ppt. 等 CDN 子域
    base = ".".join(parts[-2:])
    if base in BLOCK_HOSTS:
        return None
    return "www." + base


def discover_from_page(domain: str) -> set[str]:
    """从一个域的页面里发现新主域。"""
    html, code = http_get(f"https://{domain}/")
    if code != 200 or not html:
        return set()
    found: set[str] = set()
    for pattern in (OG_URL_RE, CANONICAL_RE, ANNOUNCE_RE):
        for match in pattern.findall(html):
            value = match if isinstance(match, str) else match[0]
            host = extract_host(value)
            if host and host != domain:
                found.add(host)
    return found


def discover_from_ct(pool_domains: list[str]) -> set[str]:
    """crt.sh 证书日志补候选；服务不稳，整体 best-effort。"""
    found: set[str] = set()
    for brand in CT_BRANDS:
        try:
            proc = subprocess.run(
                ["curl", "-sS", "-m", "15", "-o", "/dev/null", "-w", "%{http_code}",
                 f"https://crt.sh/?q={brand}&output=json"],
                capture_output=True, text=True, timeout=18,
            )
            if proc.stdout.strip() != "200":
                continue
            data = subprocess.run(
                ["curl", "-sS", "-m", "15", f"https://crt.sh/?q={brand}&output=json"],
                capture_output=True, text=True, timeout=18,
            )
            records = json.loads(data.stdout)
            for record in records:
                for name in record.get("name_value", "").split("\n"):
                    name = name.strip().lstrip("*.")
                    if not name or name.split(".")[0] in CDN_PREFIXES:
                        continue
                    host = extract_host(name)
                    if host and host not in pool_domains:
                        found.add(host)
        except Exception:  # noqa: BLE001 - CT 失败不影响主流程
            continue
    return found


def check_site(domain: str) -> tuple[bool, str | None]:
    """健康校验：HTTP 200 + 页面 title/og:url 命中品牌词。"""
    url = f"https://{domain}/"
    html, code = http_get(url)
    if code != 200 or not html:
        return False, None
    head = html[:6000].lower()  # 只看头部，避免正文外链蹭词
    if not any(marker.lower() in head for marker in BRAND_MARKERS):
        return False, None
    return True, url


def load_pool() -> dict:
    if POOL_FILE.exists():
        try:
            pool = json.loads(POOL_FILE.read_text(encoding="utf-8"))
            if isinstance(pool.get("domains"), dict) and pool["domains"]:
                return pool
        except Exception:  # noqa: BLE001 - 坏文件则重建
            pass
    stamp = now_iso()
    return {
        "updated": stamp,
        "current": "https://www.kubb.tv/",
        "domains": {
            d: {"first_seen": stamp, "last_seen": stamp, "hits": 0,
                "sources": ["seed"], "alive": True} for d in SEED_DOMAINS
        },
    }


def rewrite(url: str) -> bool:
    """把选中的 URL 写回两份页面；返回是否两份都写成功。"""
    ok = True
    for page in PAGES:
        if not page.exists():
            print(f"[warn ] 页面不存在，跳过: {page}", file=sys.stderr)
            ok = False
            continue
        text = page.read_text(encoding="utf-8")
        new, n = URL_RE.subn(lambda m: m.group(1) + url + m.group(3), text)
        if n != 1:
            print(f"[error] {page}: 匹配到 {n} 处'在线视频'卡片，预期 1 处，未写入",
                  file=sys.stderr)
            ok = False
            continue
        page.write_text(new, encoding="utf-8")
        print(f"[write] {page}")
    return ok


def main() -> int:
    ap = argparse.ArgumentParser(description="在线视频站点迁移追踪器")
    ap.add_argument("--dry-run", action="store_true", help="只探测，不改页面、不落盘")
    ap.add_argument("--no-ct", action="store_true", help="跳过 crt.sh 查询")
    ap.add_argument("--json", action="store_true", help="额外输出一行 JSON 摘要")
    args = ap.parse_args()

    pool = load_pool()
    domains = list(pool["domains"].keys())
    old_set = set(domains)
    stamp = now_iso()

    # 1) 从已知域名页面发现新域
    discovered: dict[str, set[str]] = {}
    with ThreadPoolExecutor(max_workers=4) as ex:
        futures = {ex.submit(discover_from_page, d): d for d in domains}
        for fut in as_completed(futures):
            d = futures[fut]
            try:
                for host in fut.result():
                    discovered.setdefault(host, set()).add(d)
            except Exception as exc:  # noqa: BLE001
                print(f"[warn ] 抓取 {d} 失败: {exc}", file=sys.stderr)

    # 2) CT 日志补候选
    if not args.no_ct:
        for host in discover_from_ct(domains):
            discovered.setdefault(host, set()).add("crt.sh")

    # 3) 更新候选池
    new_domains = sorted(h for h in discovered if h not in old_set)
    for host, sources in discovered.items():
        entry = pool["domains"].setdefault(
            host,
            {"first_seen": stamp, "last_seen": stamp, "hits": 0,
             "sources": [], "alive": False},
        )
        entry["last_seen"] = stamp
        entry["hits"] += 1
        for source in sources:
            if source not in entry["sources"]:
                entry["sources"].append(source)

    # 4) 健康校验所有候选
    candidates = list(pool["domains"].keys())
    alive: dict[str, str] = {}
    with ThreadPoolExecutor(max_workers=4) as ex:
        futures = {ex.submit(check_site, d): d for d in candidates}
        for fut in as_completed(futures):
            d = futures[fut]
            try:
                ok, url = fut.result()
                pool["domains"][d]["alive"] = ok
                if ok and url:
                    alive[d] = url
                    pool["domains"][d]["last_ok"] = stamp
            except Exception:  # noqa: BLE001
                pool["domains"][d]["alive"] = False

    for d in sorted(alive):
        print(f"[alive] {d}")

    # 5) 择优：当前链接若仍健康则保持，否则按命中次数降序
    current_host = extract_host(pool.get("current", "")) or "www.kubb.tv"
    if current_host in alive:
        chosen = alive[current_host]
        reason = "当前链接仍可用，保持不变"
    elif alive:
        best = sorted(alive, key=lambda d: (-pool["domains"][d]["hits"], d))[0]
        chosen = alive[best]
        reason = f"当前链接失效，切换到 {best}"
    else:
        print("[error] 全部候选均不可用，保留页面现状不写入。", file=sys.stderr)
        return 1

    print(f"[pick ] {chosen}  ({reason})")
    if new_domains:
        for host in new_domains:
            print(f"[NEW  ] 发现新域名: {host}  来源: {', '.join(sorted(discovered[host]))}")
    else:
        print("[info ] 未发现新域名")

    if args.json:
        summary = {
            "chosen": chosen, "reason": reason,
            "new_domains": new_domains, "alive": sorted(alive),
        }
        print("SUMMARY_JSON=" + json.dumps(summary, ensure_ascii=False))

    if args.dry_run:
        print("[dry-run] 未写入页面、未更新候选池。")
        return 0

    if rewrite(chosen):
        pool["current"] = chosen
        pool["updated"] = stamp
        POOL_FILE.write_text(
            json.dumps(pool, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        print(f"[pool ] 已更新 {POOL_FILE}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
