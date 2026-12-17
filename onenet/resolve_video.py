#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
在线视频站点自动择优写入。

启动时 curl 探测下列候选站，取【第一个返回 HTTP 200】的站，
把它的 URL 写进两份 index.html 的“在线视频”卡片（网页版 + App 内置版）。

用法：
    python3 resolve_video.py            # 探测并写入
    python3 resolve_video.py --dry-run  # 只探测、不写入

设计要点：
- 只替换 name: '在线视频' 那一行的 url 字段，不动其它导航项。
- 全部候选都不可用时，保留页面现状并给出明确提示（不写入坏链接）。
- 标准库实现，无第三方依赖。
"""

import argparse
import re
import subprocess
import sys
from pathlib import Path

# 候选站：按优先级排列，取第一个返回 200 的
CANDIDATES = [
    "https://www.ikanbot.com/",
    "https://www.kubb.tv/",
    "https://www.hczsbj.com/",
]

# 两份页面相对本脚本的路径
PAGES = [
    Path(__file__).resolve().parent / "index.html",
    Path(__file__).resolve().parent / "android" / "app" / "src" / "main" / "assets" / "index.html",
]

# 精准匹配“在线视频”卡片的 url 字段（保留前缀与后缀）
URL_RE = re.compile(
    r"(name:\s*'在线视频',\s*url:\s*')([^']*)(')"
)


def probe(url, timeout=12):
    """返回 (http_code, ok)；用 curl 跟随跳转，只看最终状态码。"""
    try:
        proc = subprocess.run(
            ["curl", "-sS", "-L", "-o", "/dev/null", "-m", str(timeout),
             "-w", "%{http_code}", url],
            capture_output=True,
            text=True,
            timeout=timeout + 5,
        )
        code = proc.stdout.strip()
        return (code, code == "200")
    except Exception as exc:  # noqa: BLE001 - 任何探测失败都视为不可用
        return (f"ERR:{exc}", False)


def pick() -> str | None:
    for url in CANDIDATES:
        code, ok = probe(url)
        print(f"[probe] {code:>6}  {url}")
        if ok:
            print(f"[pick ] 选中: {url}")
            return url
    return None


def rewrite(url: str) -> None:
    for page in PAGES:
        if not page.exists():
            print(f"[warn ] 页面不存在，跳过: {page}", file=sys.stderr)
            continue
        text = page.read_text(encoding="utf-8")
        new, n = URL_RE.subn(lambda m: m.group(1) + url + m.group(3), text)
        if n != 1:
            print(f"[error] {page}: 匹配到 {n} 处‘在线视频’卡片，预期 1 处，未写入",
                  file=sys.stderr)
            continue
        page.write_text(new, encoding="utf-8")
        print(f"[write] {page}")


def main() -> int:
    ap = argparse.ArgumentParser(description="在线视频站点自动择优写入")
    ap.add_argument("--dry-run", action="store_true", help="只探测，不写入页面")
    args = ap.parse_args()

    url = pick()
    if not url:
        print("[error] 所有候选站均不可用（无 HTTP 200），保留页面现状不写入。",
              file=sys.stderr)
        return 1

    if args.dry_run:
        print("[dry-run] 未写入页面。")
        return 0

    rewrite(url)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
