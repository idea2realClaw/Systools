#!/usr/bin/env python3
"""
mirror_index.py — 动态镜像发现模块 (book-downloader v5, 2026-12-14)

核心思路：不再硬编码会失效的镜像域名，而是调用 Anna's Archive Mirror Index
公开 API 实时发现当前在线的 Anna's Archive / Z-Library / LibGen / Sci-Hub 镜像。

    GET https://annas-archive.info/api/mirrors
    GET https://annas-archive.info/api/stats

降级链（任一级失败自动下一级）：
    1. 实时 API
    2. 本地缓存 (~/.cache/book-downloader/mirrors.json, TTL 30 分钟)
    3. 内置兜底列表（最近一次验证可用的官方域名）

用法：
    python3 mirror_index.py --list
    python3 mirror_index.py --project zlibrary --json
    python3 mirror_index.py --project annas_archive --verify
    python3 mirror_index.py --refresh
"""
import argparse
import json
import os
import sys
import time
import urllib.request
import ssl
from typing import Dict, List, Optional

# ── 运行时配置（全部可用环境变量覆盖）──────────────────────
API_BASE = os.environ.get("BOOK_MIRROR_API",
                          "https://annas-archive.info").rstrip("/")
MIRRORS_ENDPOINT = API_BASE + "/api/mirrors"
STATS_ENDPOINT = API_BASE + "/api/stats"

CACHE_PATH = os.path.expanduser(
    os.environ.get("BOOK_MIRROR_CACHE", "~/.cache/book-downloader/mirrors.json"))
CACHE_TTL = int(os.environ.get("BOOK_MIRROR_CACHE_TTL", "1800"))  # 30 分钟

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0.0.0 Safari/537.36"
    ),
    "Accept": "application/json",
}

# 内置兜底：API 与缓存都不可用时使用（域名会过期，需定期更新）
FALLBACK_MIRRORS: List[Dict] = [
    {"name": "Anna's Archive (.gl)", "url": "https://annas-archive.gl",
     "project": {"slug": "annas_archive"}, "category": "official",
     "status": "unknown", "uptime_percent": 0, "response_time": 0},
    {"name": "Anna's Archive (.gd)", "url": "https://annas-archive.gd",
     "project": {"slug": "annas_archive"}, "category": "official",
     "status": "unknown", "uptime_percent": 0, "response_time": 0},
    {"name": "Anna's Archive (.pk)", "url": "https://annas-archive.pk",
     "project": {"slug": "annas_archive"}, "category": "official",
     "status": "unknown", "uptime_percent": 0, "response_time": 0},
    {"name": "Z-Library (.id)", "url": "https://z-lib.id",
     "project": {"slug": "zlibrary"}, "category": "official",
     "status": "unknown", "uptime_percent": 0, "response_time": 0},
    {"name": "Z-Library (.sk)", "url": "https://z-lib.sk",
     "project": {"slug": "zlibrary"}, "category": "official",
     "status": "unknown", "uptime_percent": 0, "response_time": 0},
]


def _http_get_json(url: str, timeout: int = 15) -> dict:
    ctx = ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE
    req = urllib.request.Request(url, headers=HEADERS)
    opener = urllib.request.build_opener(urllib.request.HTTPSHandler(context=ctx))
    with opener.open(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8", errors="replace"))


def _load_cache(max_age: int = CACHE_TTL) -> Optional[list]:
    try:
        with open(CACHE_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)
        if time.time() - data.get("cached_at", 0) > max_age:
            return None
        return data.get("mirrors")
    except Exception:
        return None


def _save_cache(mirrors: list) -> None:
    try:
        os.makedirs(os.path.dirname(CACHE_PATH), exist_ok=True)
        with open(CACHE_PATH, "w", encoding="utf-8") as f:
            json.dump({"cached_at": time.time(), "mirrors": mirrors},
                      f, ensure_ascii=False, indent=2)
    except Exception as e:
        print(f"  [mirror_index] 缓存写入失败: {e}", file=sys.stderr)


def fetch_mirrors(force_refresh: bool = False, timeout: int = 15) -> List[Dict]:
    """拉取全部镜像；失败则依次降级到缓存、内置列表。"""
    if not force_refresh:
        cached = _load_cache()
        if cached:
            return cached

    try:
        data = _http_get_json(MIRRORS_ENDPOINT, timeout=timeout)
        mirrors = data.get("mirrors", [])
        if mirrors:
            _save_cache(mirrors)
            return mirrors
    except Exception as e:
        print(f"  [mirror_index] API 不可用: {type(e).__name__}: {e}", file=sys.stderr)

    cached = _load_cache(max_age=10 * 24 * 3600)  # 缓存过期也勉强用
    if cached:
        print("  [mirror_index] 使用过期本地缓存", file=sys.stderr)
        return cached

    print("  [mirror_index] 使用内置兜底列表", file=sys.stderr)
    return FALLBACK_MIRRORS


def get_stats(timeout: int = 15) -> dict:
    try:
        return _http_get_json(STATS_ENDPOINT, timeout=timeout)
    except Exception:
        return {}


def _mirror_slug(m: Dict) -> str:
    return (m.get("project") or {}).get("slug", "")


def _sort_key(m: Dict):
    """在线优先 → 官方优先 → 可用率降序 → 响应时间升序。"""
    status_rank = 0 if m.get("status") == "up" else (1 if m.get("status") == "unknown" else 2)
    cat_rank = 0 if m.get("category") == "official" else 1
    return (
        status_rank,
        cat_rank,
        -(m.get("uptime_percent") or 0),
        m.get("response_time") or 99999,
    )


def get_mirrors(project: str = "all", online_only: bool = True,
                official_only: bool = False, force_refresh: bool = False) -> List[Dict]:
    """
    project: annas_archive | zlibrary | libgen | scihub | archive | gutenberg | all
    返回按可靠性排序的镜像列表。
    """
    mirrors = fetch_mirrors(force_refresh=force_refresh)
    result = []
    for m in mirrors:
        if project != "all" and _mirror_slug(m) != project:
            continue
        if online_only and m.get("status") not in ("up", "unknown"):
            continue
        if official_only and m.get("category") != "official":
            continue
        result.append(m)
    return sorted(result, key=_sort_key)


def get_mirror_urls(project: str, online_only: bool = True,
                    official_only: bool = False) -> List[str]:
    return [m["url"] for m in get_mirrors(project, online_only, official_only)]


def get_annas_archive_mirrors() -> List[str]:
    return get_mirror_urls("annas_archive")


def get_zlibrary_mirrors() -> List[str]:
    return get_mirror_urls("zlibrary")


def get_primary(project: str, official_only: bool = True) -> Optional[str]:
    mirrors = get_mirrors(project, official_only=official_only)
    return mirrors[0]["url"] if mirrors else None


def verify_mirror(url: str, timeout: int = 8) -> bool:
    """本机实测某个镜像是否可达（API 说 up 不代表本机网络可达）。"""
    ctx = ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE
    req = urllib.request.Request(url, headers=HEADERS)
    try:
        opener = urllib.request.build_opener(urllib.request.HTTPSHandler(context=ctx))
        with opener.open(req, timeout=timeout) as resp:
            return resp.status < 500
    except Exception:
        return False


def verify_all(project: str = "all") -> List[Dict]:
    """对每个镜像做本机连通性实测，附加 local_up 字段。"""
    mirrors = get_mirrors(project)
    for m in mirrors:
        m["local_up"] = verify_mirror(m.get("url", ""))
    return mirrors


def main():
    parser = argparse.ArgumentParser(description="动态镜像发现（Anna's Archive Mirror Index API）")
    parser.add_argument("--project", default="all",
                        choices=["all", "annas_archive", "zlibrary", "libgen",
                                 "scihub", "archive", "gutenberg", "other"],
                        help="只看某个项目")
    parser.add_argument("--list", action="store_true", help="列出镜像（默认动作）")
    parser.add_argument("--json", action="store_true", help="输出 JSON")
    parser.add_argument("--refresh", action="store_true", help="强制刷新缓存")
    parser.add_argument("--verify", action="store_true", help="本机实测连通性（较慢）")
    parser.add_argument("--primary", action="store_true", help="只输出最佳镜像 URL")
    args = parser.parse_args()

    if args.primary:
        url = get_primary(args.project if args.project != "all" else "annas_archive")
        print(url or "")
        return

    mirrors = verify_all(args.project) if args.verify else get_mirrors(args.project)
    if args.json:
        print(json.dumps(mirrors, ensure_ascii=False, indent=2))
        return

    stats = get_stats()
    if stats.get("mirrors"):
        s = stats["mirrors"]
        print(f"镜像总数: {s.get('total')} | 在线: {s.get('online')} | 离线: {s.get('offline')}")
    print(f"{'项目':<15}{'状态':<8}{'可用率':<9}{'响应':<9}URL")
    for m in mirrors:
        slug = _mirror_slug(m)
        status = m.get("status", "?")
        if "local_up" in m:
            status += "(本机OK)" if m["local_up"] else "(本机不通)"
        print(f"{slug:<15}{status:<8}{str(m.get('uptime_percent',0))+'%':<9}"
              f"{str(m.get('response_time',0))+'ms':<9}{m.get('url','')}")


if __name__ == "__main__":
    main()
