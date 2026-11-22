"""Shared helpers: ffmpeg discovery, duration parsing, font handling, escaping.

All paths are kept Windows-safe. ffmpeg on this machine is the Gyan WinGet
full build (8.1.1) which ships libx264/libass/libfreetype/drawtext/showwaves.
"""
import os
import re
import shutil
import subprocess

# Known full-build ffmpeg locations on this Windows machine (avoid the精简版).
_FFMPEG_CANDIDATES = [
    r"C:\Users\zhuxi\AppData\Local\Microsoft\WinGet\Packages\Gyan.FFmpeg_Microsoft.Winget.Source_8wekyb3d8bbwe\ffmpeg-8.1.1-full_build\bin\ffmpeg.exe",
    r"C:\Users\zhuxi\AppData\Local\Microsoft\WinGet\Packages\Gyan.FFmpeg_Microsoft.Winget.Source_8wekyb3d8bbwe\ffmpeg-7.1-full_build\bin\ffmpeg.exe",
]

# Windows system fonts that carry Chinese glyphs.
_FONT_MAP = {
    "simhei": "simhei.ttf",       # 黑体（最稳，单 TTF）
    "msyh": "msyh.ttc",           # 微软雅黑
    "msyhbd": "msyhbd.ttc",       # 雅黑粗体
    "simsun": "simsun.ttc",       # 宋体
    "inkfree": "Inkfree.ttf",     # 手写体（仅拉丁字形）
}
_FONT_DIRS = [
    r"C:\Windows\Fonts",
]


def get_ffmpeg():
    for c in _FFMPEG_CANDIDATES:
        if os.path.exists(c):
            return c
    p = shutil.which("ffmpeg")
    if p:
        return p
    raise RuntimeError("找不到 ffmpeg，请确认已安装 Gyan 全功能版（含 libass/showwaves）。")


def get_ffprobe():
    for c in _FFMPEG_CANDIDATES:
        probe = os.path.join(os.path.dirname(c), "ffprobe.exe")
        if os.path.exists(probe):
            return probe
    p = shutil.which("ffprobe")
    if p:
        return p
    raise RuntimeError("找不到 ffprobe。")


def run(cmd, **kw):
    """Run a command, return CompletedProcess. Raises on non-zero unless check=False."""
    if isinstance(cmd, str):
        cmd = cmd.split()
    return subprocess.run(cmd, capture_output=True, text=True, **kw)


def get_duration(ff, path):
    """Parse media duration in seconds from `ffmpeg -i` stderr (reliable for wav)."""
    try:
        r = run([ff, "-i", path])
    except Exception:
        return 0.0
    # ffmpeg prints the Duration line to stderr
    txt = (r.stderr or "") + (r.stdout or "")
    m = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", txt)
    if not m:
        return 0.0
    h, mi, s = m.groups()
    return int(h) * 3600 + int(mi) * 60 + float(s)


def ensure_font(workdir, font_name="simhei"):
    """Copy a system font into workdir and return its (relative) filename.

    ffmpeg drawtext/fontsdir on Windows chokes on the 'C:' colon in absolute
    fontfile paths, so we always copy the font next to the working files and
    reference it by base name / via fontsdir=.
    """
    base = _FONT_MAP.get(font_name.lower(), font_name)
    src = None
    for d in _FONT_DIRS:
        cand = os.path.join(d, base)
        if os.path.exists(cand):
            src = cand
            break
    if not src:
        # Fallback: let libass resolve by family name (may fail for CJK).
        return font_name
    dst = os.path.join(workdir, os.path.basename(base))
    if not os.path.exists(dst):
        shutil.copy(src, dst)
    return os.path.basename(base)


def esc_ass_text(s):
    """Escape special chars for an ASS dialogue line."""
    return (s.replace("\\", "\\\\")
             .replace("{", "\\{")
             .replace("}", "\\}")
             .replace(",", "\\,")
             .replace(":", "\\:"))


def write_filter_file(path, graph):
    """Write a single-line filtergraph file for ffmpeg `-/filter_complex <path>`.

    ffmpeg 8.x requires the file content to be ONE line (chains joined by ';');
    newlines break parsing ('Trailing garbage after a filter').
    """
    single = graph.replace("\n", " ").strip()
    # collapse multiple spaces
    single = re.sub(r"\s+", " ", single)
    with open(path, "w", encoding="utf-8") as f:
        f.write(single)
    return path
