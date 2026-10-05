#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
同步 www.idea2real.cn 到本地镜像 (broadcast/site/)

用途：当远端主站内容更新后，用本脚本一键把最新静态内容拉回本地，
      保持 broadcast/site/ 与线上一致（含 crypto.html 的 CDN→本地改写）。

依赖：仅 Python 标准库（urllib），无任何第三方包。

用法：
  python broadcast/sync_site.py           # 拉取并覆盖更新
  python broadcast/sync_site.py --dry     # 仅检查远端是否有更新（不改变文件）
  python broadcast/sync_site.py --check   # 同 --dry

说明：
  - 所有请求走直连（不使用系统代理），超时 30s。
  - crypto.html 中的 crypto-js CDN 引用会自动改写为本地 js/crypto-js.min.js，
    保证镜像离线可用。
  - 若 zhuantizi 子页日后新增本地资源，请在下方 FILES 列表补充对应 (远程路径, 本地相对路径)。
"""
import os
import sys
import urllib.request
import urllib.error

BASE = "https://www.idea2real.cn"
HERE = os.path.dirname(os.path.abspath(__file__))
SITE_DIR = os.path.join(HERE, "site")

UA = {"User-Agent": "Mozilla/5.0 (compatible; DragonServer-Mirror/1.0)"}

# (远程路径, 本地相对路径) —— 保持与 www.idea2real.cn 当前结构一致
FILES = [
    ("/", "index.html"),
    ("/crypto.html", "crypto.html"),
    ("/zhuantizi/", "zhuantizi/index.html"),
    ("/zhuantizi/css/style.css?v=1.1.4", "zhuantizi/css/style.css"),
    ("/zhuantizi/js/app.js?v=1.1.4", "zhuantizi/js/app.js"),
    ("/zhuantizi/manifest.json", "zhuantizi/manifest.json"),
    ("/zhuantizi/icons/icon-192.png", "zhuantizi/icons/icon-192.png"),
    ("/zhuantizi/icons/icon-512.png", "zhuantizi/icons/icon-512.png"),
]

CRYPTO_JS_CDN = "https://cdnjs.cloudflare.com/ajax/libs/crypto-js/4.2.0/crypto-js.min.js"
CRYPTO_JS_LOCAL = "js/crypto-js.min.js"


def ensure_dir(path):
    os.makedirs(os.path.dirname(path), exist_ok=True)


def fetch(url):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read()


def main():
    dry = "--dry" in sys.argv or "--check" in sys.argv
    os.makedirs(SITE_DIR, exist_ok=True)
    changed = 0
    for remote, local in FILES:
        url = BASE + remote
        try:
            data = fetch(url)
        except Exception as e:
            print(f"  ✗ {remote} 拉取失败：{e}")
            continue

        dest = os.path.join(SITE_DIR, local)
        if os.path.exists(dest):
            old = open(dest, "rb").read()
            if old == data:
                print(f"  = {local} 未变化（{len(data)}B）")
                continue

        if dry:
            print(f"  ~ {local} 远端有更新（{len(data)}B）")
            changed += 1
            continue

        # crypto.html：把 CDN 引用改写为本地，保证离线可用
        if local == "crypto.html":
            text = data.decode("utf-8", errors="ignore")
            if CRYPTO_JS_CDN in text:
                text = text.replace(CRYPTO_JS_CDN, CRYPTO_JS_LOCAL)
                data = text.encode("utf-8")

        ensure_dir(dest)
        with open(dest, "wb") as f:
            f.write(data)
        print(f"  ✓ {local} 已更新（{len(data)}B）")
        changed += 1

    # crypto-js 本地化（离线可用）
    try:
        jdata = fetch(CRYPTO_JS_CDN)
        jdest = os.path.join(SITE_DIR, CRYPTO_JS_LOCAL)
        if not os.path.exists(jdest) or open(jdest, "rb").read() != jdata:
            if dry:
                print(f"  ~ {CRYPTO_JS_LOCAL} 远端有更新（{len(jdata)}B）")
            else:
                ensure_dir(jdest)
                with open(jdest, "wb") as f:
                    f.write(jdata)
                print(f"  ✓ {CRYPTO_JS_LOCAL} 已更新（{len(jdata)}B）")
            changed += 1
        else:
            print(f"  = {CRYPTO_JS_LOCAL} 未变化（{len(jdata)}B）")
    except Exception as e:
        print(f"  ✗ crypto-js 下载失败：{e}")

    print(f"\n完成。{'检测到 ' + str(changed) + ' 项待更新' if dry else '本次同步 ' + str(changed) + ' 项'}。")


if __name__ == "__main__":
    main()
