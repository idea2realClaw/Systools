"""定位一个支持 drawtext/subtitles 的 ffmpeg（含 freetype/libass）。
优先 PATH 中的 ffmpeg；否则用 imageio-ffmpeg 的静态全功能二进制；
若仍未就绪则自动 pip 安装 imageio-ffmpeg 后重试。
"""
import os
import shutil
import subprocess
import sys

VENV_PY = "/Users/zhuxiaodong/.workbuddy/binaries/python/envs/default/bin/python3"


def _has_filter(ff: str, filt: str) -> bool:
    try:
        out = subprocess.run([ff, "-hide_banner", "-filters"],
                             capture_output=True, text=True, timeout=30).stdout
        return f" {filt} " in out
    except Exception:
        return False


def _has_subtitle_support(ff: str) -> bool:
    return _has_filter(ff, "drawtext") or _has_filter(ff, "subtitles")


def get_ffmpeg() -> str:
    # 1) PATH
    p = shutil.which("ffmpeg")
    if p and _has_subtitle_support(p):
        return p
    # 2) imageio-ffmpeg（当前解释器）
    try:
        import imageio_ffmpeg
        cand = imageio_ffmpeg.get_ffmpeg_exe()
        if os.path.exists(cand) and _has_subtitle_support(cand):
            return cand
    except Exception:
        pass
    # 3) imageio-ffmpeg（受控 venv 解释器）
    if os.path.exists(VENV_PY):
        try:
            out = subprocess.run(
                [VENV_PY, "-c", "import imageio_ffmpeg,os;print(imageio_ffmpeg.get_ffmpeg_exe())"],
                capture_output=True, text=True, timeout=30).stdout.strip()
            if out and os.path.exists(out) and _has_subtitle_support(out):
                return out
        except Exception:
            pass
    # 4) 已知静态二进制路径
    known = ("/Users/zhuxiaodong/.workbuddy/binaries/python/envs/default/lib/"
             "python3.13/site-packages/imageio_ffmpeg/binaries/ffmpeg-macos-aarch64-v7.1")
    if os.path.exists(known) and _has_subtitle_support(known):
        return known
    # 5) 自动安装 imageio-ffmpeg 到当前解释器
    try:
        subprocess.run([sys.executable, "-m", "pip", "install", "-q", "imageio-ffmpeg"],
                      check=False, timeout=300)
        import importlib
        import imageio_ffmpeg
        importlib.reload(imageio_ffmpeg)
        cand = imageio_ffmpeg.get_ffmpeg_exe()
        if os.path.exists(cand):
            return cand
    except Exception:
        pass
    raise RuntimeError(
        "找不到支持字幕的 ffmpeg。请手动安装：brew install ffmpeg 或 pip install imageio-ffmpeg"
    )


def get_duration(ff: str, path: str) -> float:
    """读取媒体时长（秒）。优先解析 ffmpeg -i 的 Duration 行（对所有格式可靠）。"""
    import re
    try:
        r = subprocess.run([ff, "-hide_banner", "-i", path],
                          capture_output=True, text=True, timeout=60)
    except Exception:
        return 0.0
    txt = r.stderr + r.stdout
    m = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", txt)
    if m:
        h, m2, s = (float(x) for x in m.groups())
        return h * 3600 + m2 * 60 + s
    # 兜底：尝试 csv 方式
    try:
        out = subprocess.run(
            [ff, "-hide_banner", "-i", path, "-show_entries", "format=duration",
             "-of", "csv=p=0", "-v", "quiet"],
            capture_output=True, text=True, timeout=60).stdout.strip()
        return float(out.splitlines()[0])
    except Exception:
        return 0.0


def run(cmd, timeout=600):
    print("[ffmpeg] " + " ".join(cmd)[:400])
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    if r.returncode != 0:
        print("STDERR:\n" + (r.stderr or "")[-2000:])
        raise RuntimeError(f"ffmpeg 失败 (exit {r.returncode})")
    return r
