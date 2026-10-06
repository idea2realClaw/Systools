#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
龙族广播网站镜像同步脚本 (纯标准库, 跨平台)

将 www.idea2real.cn 的全部静态内容重新拉取到本目录 site/ 下，
并自动把 crypto.html 中对 cdnjs 的 CryptoJS 引用改写为本地 js/crypto-js.min.js，
保证镜像完全离线可用。

用法:
  python sync_site.py            # 拉取并覆盖更新（仅更新有变化的文件）
  python sync_site.py --dry      # 仅检查远端是否有更新，不改变任何文件
  python sync_site.py --force    # 忽略差异，强制覆盖全部文件

说明:
  - 站点内容清单 (MANIFEST) 为固定列表，覆盖主站全部页面与资源。
  - crypto.html 中的 cdnjs 引用会被改写为本地路径，其余内容原样保留。
"""
import sys
import os
import re
import time
import hashlib
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError

BASE = "https://www.idea2real.cn"
CRYPTOJS_CDN = "https://cdnjs.cloudflare.com/ajax/libs/crypto-js/4.2.0/crypto-js.min.js"

# (远端路径或完整 URL, 本地相对路径 site/ 之下)
MANIFEST = [
    ("/", "index.html"),
    ("/crypto.html", "crypto.html"),
    ("/zhuantizi/", "zhuantizi/index.html"),
    ("/zhuantizi/css/style.css?v=1.1.4", "zhuantizi/css/style.css"),
    ("/zhuantizi/js/app.js?v=1.1.4", "zhuantizi/js/app.js"),
    ("/zhuantizi/manifest.json", "zhuantizi/manifest.json"),
    ("/zhuantizi/icons/icon-192.png", "zhuantizi/icons/icon-192.png"),
    ("/zhuantizi/icons/icon-512.png", "zhuantizi/icons/icon-512.png"),
    ("/zhuantizi/icons/maskable-512.png", "zhuantizi/icons/maskable-512.png"),
    (CRYPTOJS_CDN, "js/crypto-js.min.js"),
]

# 篆体字字库: fonts/ 下 8 个 woff2 (最大 6.8MB, 合计约 20MB) + CSS 引用的 ttf
# ⚠️ 早期镜像曾漏掉 fonts/ 与 data/, 导致 /zhuantizi/ 打开后"字库加载失败"。
#    这两组是页面运行必需, 绝不可从 MANIFEST 中移除。
_ZT_FONTS = [
    "ChongXiSmallSeal.mini.woff2", "ChongXiSmallSeal.full.woff2",
    "CaoShu.mini.woff2", "CaoShu.full.woff2",
    "JinWen.mini.woff2", "JinWen.full.woff2",
    "JiaGuWen.mini.woff2", "JiaGuWen.full.woff2",
    "LXGWSeal-Regular.ttf",
]
MANIFEST += [(f"/zhuantizi/fonts/{n}", f"zhuantizi/fonts/{n}") for n in _ZT_FONTS]

# 篆体字字库元数据与简繁映射表
_ZT_DATA = [
    "seal-covered.json", "seal-mini.json", "seal-online.json",
    "cao-covered.json", "cao-mini.json",
    "jin-covered.json", "jin-mini.json",
    "jia-covered.json", "jia-mini.json",
    "simp_to_trad.json", "s2t-complete.json",
]
MANIFEST += [(f"/zhuantizi/data/{n}", f"zhuantizi/data/{n}") for n in _ZT_DATA]

PROJECT_ROOT = Path(__file__).resolve().parent
# 龙族统一数据根目录：D:\DragonServer（ftp / www / hub）
# 站点内容在 D:\DragonServer\www，可用环境变量 WEB_ROOT 覆盖
DRAGON_ROOT = Path(os.environ.get("DRAGON_ROOT") or r"D:\DragonServer")
SITE_DIR = Path(os.environ.get("WEB_ROOT") or str(DRAGON_ROOT / "www"))
TIMEOUT = 120   # 字库单文件最大 6.8MB, 超时给足

UA = {"User-Agent": "Mozilla/5.0 (compatible; DragonServer-Sync/1.0)"}


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()[:16]


def fetch(url: str) -> bytes:
    req = Request(url, headers=UA)
    with urlopen(req, timeout=TIMEOUT) as resp:
        return resp.read()


def local_path(rel: str) -> Path:
    return SITE_DIR / rel


def rewrite_crypto_html(data: bytes) -> bytes:
    """把 crypto.html 中的 cdnjs CryptoJS 引用改写为本地路径。"""
    text = data.decode("utf-8", errors="ignore")
    new_text = re.sub(
        r'src="https://cdnjs\.cloudflare\.com/ajax/libs/crypto-js/[^"]*"',
        'src="js/crypto-js.min.js"',
        text,
    )
    return new_text.encode("utf-8")


def rewrite_manifest(data: bytes) -> bytes:
    """manifest.json 里图标写的是远端绝对地址, 改为站点内相对路径, 保证离线可用。"""
    text = data.decode("utf-8", errors="ignore")
    new_text = text.replace(f"{BASE}/zhuantizi/", "")
    return new_text.encode("utf-8")


def backup_local(rel: str, data: bytes) -> str:
    """覆盖前把本地版本备份到 site/.backups/<时间戳>/ 下。

    站点内容可被 FTP(web 账号) 或手工直接修改；同步镜像时会无条件覆盖，
    若不备份，这些本地改动会被静默抹掉。
    """
    dst = local_path(rel)
    if not dst.exists():
        return ""
    try:
        old = dst.read_bytes()
        if hashlib.sha256(old).hexdigest() == hashlib.sha256(data).hexdigest():
            return ""
        bdir = SITE_DIR / ".backups" / time.strftime("%Y%m%d-%H%M%S")
        bfile = bdir / rel
        bfile.parent.mkdir(parents=True, exist_ok=True)
        bfile.write_bytes(old)
        return f" (旧版已备份 {bfile.relative_to(SITE_DIR).as_posix()})"
    except Exception:
        return ""


def sync_file(remote: str, rel: str, dry: bool, force: bool) -> str:
    url = remote if remote.startswith("http") else (BASE + remote)
    try:
        data = fetch(url)
    except (HTTPError, URLError) as e:
        return f"❌ 下载失败 {url} -> {e}"

    # 对 crypto.html 做本地化改写
    if rel == "crypto.html":
        data = rewrite_crypto_html(data)
    # manifest.json 图标改相对路径
    if rel == "zhuantizi/manifest.json":
        data = rewrite_manifest(data)

    dst = local_path(rel)
    status = ""
    if dst.exists():
        old = dst.read_bytes()
        if sha256(old) == sha256(data):
            return f"✅ 无变化   {rel}"
        if not force and not dry:
            note = backup_local(rel, data)
            dst.write_bytes(data)
            return f"🔄 已更新   {rel}  ({len(data)} bytes){note}"
        if dry:
            return f"🔄 需更新   {rel}  (本地 {len(old)} / 远端 {len(data)} bytes)"
        # force
        note = backup_local(rel, data)
        dst.write_bytes(data)
        return f"🔄 已强制覆盖 {rel}  ({len(data)} bytes){note}"
    else:
        if dry:
            return f"➕ 需新增   {rel}  ({len(data)} bytes)"
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_bytes(data)
        return f"➕ 已新增   {rel}  ({len(data)} bytes)"


def main():
    dry = "--dry" in sys.argv
    force = "--force" in sys.argv
    mode = "【演习 dry-run】" if dry else ("【强制 force】" if force else "【正式同步】")
    print(f"🐉 龙族广播网站镜像同步 {mode}")
    print(f"   远端: {BASE}")
    print(f"   本地: {SITE_DIR}")
    print("-" * 50)
    for remote, rel in MANIFEST:
        msg = sync_file(remote, rel, dry, force)
        print(msg)
    print("-" * 50)
    if dry:
        print("演习完成，未改动任何文件。去掉 --dry 以真正执行同步。")
    else:
        print("同步完成。重新访问 http://localhost:<端口>/ 即可看到最新内容。")


if __name__ == "__main__":
    main()
