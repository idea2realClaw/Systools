#!/usr/bin/env python3
"""微信视频号 sph 分享链接解析并下载原画 MP4。

用法：
    python3 wx_sph_download.py "https://weixin.qq.com/sph/ATRUW207zX" -o /输出目录
    python3 wx_sph_download.py ATRUW207zX --resolve-only

依赖：pip3 install cryptography
"""

import argparse
import base64
import json
import os
import re
import sys
import uuid
import urllib.request

try:
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
except ImportError:
    sys.exit("缺少依赖，请先执行：pip3 install cryptography")

BASE = "https://ffmpegtool.com"
UA = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36"
)


def post_json(path, payload=None, extra_headers=None, timeout=60):
    headers = {
        "User-Agent": UA,
        "Origin": BASE,
        "Referer": BASE + "/parse/wechat-channels",
    }
    if extra_headers:
        headers.update(extra_headers)
    data = None
    if payload is not None:
        data = json.dumps(payload, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(BASE + path, data=data, headers=headers, method="POST")
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def normalize_url(raw):
    """接受完整链接、带中文的分享文案，或纯 sph ID。"""
    raw = (raw or "").strip()
    m = re.search(r"https?://[^\s，。！？、\"'<>（）]+", raw)
    url = m.group(0) if m else raw
    url = url.rstrip(".,;，。；")
    if re.fullmatch(r"[A-Za-z0-9]{6,}", url):
        url = "https://weixin.qq.com/sph/" + url
    if "weixin.qq.com/sph/" not in url and "channels.weixin.qq.com" not in url:
        raise ValueError("不是有效的视频号分享链接或 sph ID：" + raw)
    return url


def resolve(share_url):
    """走 gate + AES-GCM + parse，返回规范化结果 JSON。"""
    request_id = str(uuid.uuid4())
    visitor_id = str(uuid.uuid4())
    session_id = str(uuid.uuid4())

    gate = post_json("/api/parse/gate", extra_headers={"X-Request-ID": request_id})
    if gate.get("code") != 0:
        raise RuntimeError("gate 失败：" + str(gate.get("message") or gate))
    info = gate.get("data") or {}
    if info.get("vr") != 1 or not info.get("tk") or not info.get("k"):
        raise RuntimeError("gate 返回了不支持的 vr：" + str(info.get("vr")))

    tk = info["tk"]
    key = base64.b64decode(info["k"])
    aes = AESGCM(key)

    plaintext = json.dumps(
        {
            "text": share_url,
            "requestId": request_id,
            "visitorId": visitor_id,
            "sessionId": session_id,
            "loadMore": False,
        },
        separators=(",", ":"),
        ensure_ascii=False,
    ).encode("utf-8")
    iv = os.urandom(12)
    ciphertext = aes.encrypt(iv, plaintext, tk.encode("utf-8"))

    body = {
        "tk": tk,
        "pl": base64.b64encode(ciphertext).decode("ascii"),
        "iv": base64.b64encode(iv).decode("ascii"),
        "vr": 1,
        "requestId": request_id,
    }
    result = post_json(
        "/api/parse", body, extra_headers={"X-Request-ID": request_id}, timeout=120
    )
    if result.get("code") != 0:
        raise RuntimeError("parse 失败：" + str(result.get("message") or result))

    data = result.get("data") or {}
    if data.get("vr") == 1 and isinstance(data.get("data"), str):
        data = json.loads(
            aes.decrypt(
                base64.b64decode(data["iv"]),
                base64.b64decode(data["data"]),
                tk.encode("utf-8"),
            )
        )
    return data


def choose_video(result, prefer):
    videos = result.get("videos") or []
    if not videos:
        images = result.get("images") or []
        hint = ("检测到 %d 张图片，可能是图集。" % len(images)) if images else ""
        raise RuntimeError("解析结果没有视频；可能是图集、音频、私密或已删除内容。" + hint)
    for video in videos:
        if (video.get("codec") or "").lower() == prefer:
            return video
    return videos[0]


def safe_name(text, fallback):
    text = re.sub(r'[\\/:*?"<>|\r\n\t]+', "_", text or "").strip().strip(".")
    text = re.sub(r"\s+", " ", text)
    if len(text) > 60:
        text = text[:60].rstrip()
    return text or fallback


def download(video, out_path):
    url = video.get("url") or video.get("playbackUrl") or video.get("backupUrl")
    if not url:
        raise RuntimeError("视频条目没有可用 URL")
    req = urllib.request.Request(
        url, headers={"User-Agent": UA, "Referer": "https://channels.weixin.qq.com/"}
    )
    expected = video.get("size") or 0
    got = 0
    with urllib.request.urlopen(req, timeout=180) as resp, open(out_path, "wb") as f:
        while True:
            chunk = resp.read(1024 * 1024)
            if not chunk:
                break
            f.write(chunk)
            got += len(chunk)
    with open(out_path, "rb") as f:
        head = f.read(12)
    if head[4:8] != b"ftyp":
        raise RuntimeError("下载内容不是合法 MP4（文件头异常）")
    if expected and got != expected:
        raise RuntimeError("文件大小不符：期望 %d，实际 %d" % (expected, got))
    return got


def main():
    parser = argparse.ArgumentParser(
        description="解析微信视频号 sph 分享链接并下载 H.264/H.265 原画 MP4"
    )
    parser.add_argument("url", help="分享链接、整段分享文案，或 sph ID")
    parser.add_argument("-o", "--output-dir", default=".", help="输出目录，默认当前目录")
    parser.add_argument(
        "-f", "--format", choices=["h264", "h265"], default="h264", help="优先编码，默认 h264"
    )
    parser.add_argument("--resolve-only", action="store_true", help="只解析并打印结果，不下载")
    args = parser.parse_args()

    share_url = normalize_url(args.url)
    result = resolve(share_url)
    if args.resolve_only:
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return

    video = choose_video(result, args.format)
    title = result.get("title") or "视频号视频"
    author = result.get("author") or ""
    stem = safe_name((author + "_" if author else "") + title, "wechat_channels_video")
    os.makedirs(args.output_dir, exist_ok=True)
    out_path = os.path.join(args.output_dir, stem + ".mp4")
    index = 1
    while os.path.exists(out_path):
        out_path = os.path.join(args.output_dir, stem + "_%d.mp4" % index)
        index += 1

    size = download(video, out_path)
    print("已保存: " + out_path)
    print(
        "编码: %s | 大小: %d 字节 | 来源: %s"
        % (video.get("quality") or video.get("codec") or "?", size, share_url)
    )


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print("失败: " + str(exc), file=sys.stderr)
        sys.exit(1)
