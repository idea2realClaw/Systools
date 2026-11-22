"""素材获取：下载音频、按主题搜集图片、获取歌词。
仅使用标准库 + 外部工具（yt-dlp / ffmpeg），不引入额外 Python 依赖。
"""
import os
import json
import shutil
import subprocess
import time
import urllib.request
import urllib.parse
import random

VENV_PY = "/Users/zhuxiaodong/.workbuddy/binaries/python/envs/default/bin/python3"


# ---------------- 音频下载 ----------------
def _venv_yt_dlp():
    cand = os.path.join(os.path.dirname(VENV_PY), "yt-dlp")
    return cand if os.path.exists(cand) else None


def _ensure_yt_dlp():
    """优先用受控 venv 里的新版 yt-dlp（系统旧版常导致 YouTube 403）。"""
    v = _venv_yt_dlp()
    if v:
        return v
    if shutil.which("yt-dlp"):
        return "yt-dlp"
    subprocess.run([VENV_PY, "-m", "pip", "install", "-q", "yt-dlp"],
                   check=False, timeout=300)
    v = _venv_yt_dlp()
    if v:
        return v
    raise RuntimeError("未找到 yt-dlp，无法下载音频")


def _js_runtime_args():
    """YouTube 需要 JS runtime 解挑战，缺了会 403。优先受控 node。"""
    node = "/Users/zhuxiaodong/.workbuddy/binaries/node/versions/22.22.2/bin/node"
    if os.path.exists(node):
        return ["--js-runtimes", f"node:{node}"]
    for name, rt in (("deno", "deno"), ("node", "node")):
        p = shutil.which(name)
        if p:
            return ["--js-runtimes", f"{rt}:{p}"]
    return []


def download_audio(query: str, out_dir: str, is_url: bool = False) -> str:
    """下载歌曲音频为 mp3，返回文件路径。"""
    os.makedirs(out_dir, exist_ok=True)
    ydl = _ensure_yt_dlp()
    target = query if is_url else f"ytsearch1:{query} audio"
    out_tmpl = os.path.join(out_dir, "audio.%(ext)s")
    cmd = [ydl] + _js_runtime_args() + [
        "-x", "--audio-format", "mp3", "--audio-quality", "0",
        "-o", out_tmpl, "--no-playlist", target]
    print(f"[audio] 下载中: {query}")
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=600)
    if r.returncode != 0:
        print(r.stderr[-1500:])
        raise RuntimeError("音频下载失败")
    # 找到生成的 mp3
    for f in os.listdir(out_dir):
        if f.startswith("audio") and f.endswith(".mp3"):
            return os.path.join(out_dir, f)
    raise RuntimeError("未找到下载的音频文件")


def download_video(query: str, out_dir: str, max_height: int = 0):
    """按主题搜索并下载视频（用于 MTV 画面素材）。
    多个查询词 × 多种格式依次尝试，任一成功即返回。全部失败返回 None。
    max_height<=0 表示不限制，直接下载最高画质（best）。
    """
    os.makedirs(out_dir, exist_ok=True)
    ydl = _ensure_yt_dlp()
    queries = [
        f"{query} biography documentary",
        f"{query} biography",
        query,
    ]
    formats = ["bv*+ba/b", "best"]
    if max_height and max_height > 0:
        formats.insert(0, f"bv*[height<={max_height}]+ba/b[height<={max_height}]")
    for qi, q in enumerate(queries):
        for fi, fmt in enumerate(formats):
            tag = f"v{qi}{fi}"
            out_tmpl = os.path.join(out_dir, f"{tag}.%(ext)s")
            print(f"[video] 尝试: '{q}' [{fmt}]")
            cmd = [ydl] + _js_runtime_args() + [
                "-f", fmt, "--merge-output-format", "mp4",
                "-o", out_tmpl, "--no-playlist", f"ytsearch1:{q}"]
            r = subprocess.run(cmd, capture_output=True, text=True, timeout=900)
            if r.returncode != 0:
                print("  失败:", (r.stderr or "").strip().splitlines()[-1][:160])
                continue
            for f in sorted(os.listdir(out_dir)):
                if f.startswith(tag) and f.endswith((".mp4", ".mkv", ".webm", ".mov")):
                    p = os.path.join(out_dir, f)
                    if os.path.getsize(p) > 100000:
                        print(f"[video] 成功: {p}")
                        return p
    print("[video] 全部尝试失败")
    return None


# ---------------- 图片素材（Wikimedia Commons 自由版权） ----------------
# Wikimedia 要求可识别、含联系方式的 User-Agent，否则触发 robot policy / 429
UA = ("MTVMaker/1.0 (local personal test tool; "
      "contact: local-user) python-urllib/3")


def _http_get_json(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _http_download(url, dest, retries=3, delay=1.0):
    """带 429 退避重试的下载，避免被 Wikimedia 限流。"""
    import time
    last = None
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=60) as resp, open(dest, "wb") as f:
                f.write(resp.read())
            return True
        except Exception as e:
            last = e
            code = getattr(e, "code", None)
            if code in (429, 503) or "429" in str(e):
                wait = delay * (2 ** attempt)
                print(f"[img] 被限流，{wait:.1f}s 后重试 ({attempt+1}/{retries})")
                time.sleep(wait)
            else:
                break
    raise last if last else RuntimeError("下载失败")


def gather_images(theme: str, out_dir: str, count: int = 12) -> list:
    """按主题从 Wikimedia Commons 搜索并下载自由版权图片。"""
    os.makedirs(out_dir, exist_ok=True)
    imgs = []
    try:
        api = "https://commons.wikimedia.org/w/api.php"
        params = {
            "action": "query", "generator": "search",
            "gsrsearch": theme, "gsrnamespace": "6", "gsrlimit": str(count * 2),
            "prop": "imageinfo", "iiprop": "url|mime", "iiurlwidth": "1920",
            "format": "json",
        }
        url = api + "?" + urllib.parse.urlencode(params)
        data = _http_get_json(url)
        pages = data.get("query", {}).get("pages", {})
        for pid, page in pages.items():
            ii = page.get("imageinfo", [{}])[0]
            mime = ii.get("mime", "")
            if not mime.startswith("image"):
                continue
            thumb = ii.get("thumburl") or ii.get("url")
            if not thumb:
                continue
            ext = os.path.splitext(urllib.parse.urlparse(thumb).path)[1] or ".jpg"
            dest = os.path.join(out_dir, f"img{len(imgs)+1:02d}{ext}")
            try:
                _http_download(thumb, dest)
                if os.path.getsize(dest) > 5000:
                    imgs.append(dest)
            except Exception as e:
                print(f"[img] 下载失败: {e}")
            # 礼貌抓取：每次下载之间留间隔
            time.sleep(0.8)
            if len(imgs) >= count:
                break
    except Exception as e:
        print(f"[img] Wikimedia 搜索失败: {e}")

    if not imgs:
        print("[img] 未获取到网络图片，生成占位图用于流程验证")
        imgs = _placeholder_images(out_dir, count)
    return imgs


def _placeholder_images(out_dir: str, count: int) -> list:
    ff = shutil.which("ffmpeg") or "/opt/homebrew/bin/ffmpeg"
    hues = [random.randint(0, 360) for _ in range(count)]
    out = []
    for i, h in enumerate(hues):
        dest = os.path.join(out_dir, f"ph{i+1:02d}.png")
        subprocess.run([
            ff, "-y", "-f", "lavfi", "-i",
            f"color=c=0x000000:s=1920x1080,geq=r='{h}':g='{h}':b='{h}'",
            "-frames:v", "1", dest
        ], capture_output=True, timeout=60)
        out.append(dest)
    return out


# ---------------- 歌词获取 ----------------
def fetch_lyrics(artist: str, title: str) -> list:
    """从 lyrics.ovh 获取纯歌词，返回行列表（无时间）。"""
    try:
        a = urllib.parse.quote(artist.strip())
        t = urllib.parse.quote(title.strip())
        url = f"https://api.lyrics.ovh/v1/{a}/{t}"
        data = _http_get_json(url)
        lyrics = data.get("lyrics")
        if lyrics:
            lines = [l.rstrip() for l in lyrics.splitlines() if l.strip()]
            if lines:
                return lines
    except Exception as e:
        print(f"[lyrics] 获取失败: {e}")
    return []


def parse_lyrics_file(path: str) -> list:
    """解析 .lrc（带时间）或纯文本歌词，返回 [(start, end, text), ...] 暂未定时序留空。
    这里返回纯文本行（时序在 build 阶段按音频时长分配）。"""
    with open(path, "r", encoding="utf-8", errors="ignore") as f:
        raw = f.read()
    lines = []
    for ln in raw.splitlines():
        ln = ln.strip()
        if not ln:
            continue
        # 去掉 [mm:ss.xx] 这类 lrc 时间戳，仅保留文本
        while ln.startswith("[") and "]" in ln:
            ln = ln.split("]", 1)[1].strip()
        if ln:
            lines.append(ln)
    return lines
