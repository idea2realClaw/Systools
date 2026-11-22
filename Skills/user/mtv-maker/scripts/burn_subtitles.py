"""烧录 SRT 字幕到视频（卡拉OK式手写体 + 半透明灰底板 + 底部居中）。

独立于 mtv.py，可在任何已有的视频+字幕对上调用。
复用 ffmpeg_util.get_ffmpeg() 拿到支持 libass 的 ffmpeg（imageio-ffmpeg 静态 7.1）。

用法：
  python3 scripts/burn_subtitles.py --video in.mp4 --srt in.srt --out out.mp4
  python3 scripts/burn_subtitles.py --video in.mp4 --srt in.srt --out out.mp4 \\
      --font "Snell Roundhand" --font-size 28 --margin-v 50
"""
from __future__ import annotations
import argparse
import os
import shlex
import subprocess
import sys

# 允许直接运行此脚本（python3 scripts/burn_subtitles.py ...）
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from scripts.ffmpeg_util import get_ffmpeg  # noqa: E402


def build_style(font: str, font_size: int, margin_v: int, gray_alpha: str = "80") -> str:
    """构造 libass force_style 字符串。
    BorderStyle=4 = opaque box（带 BackColour）；gray_alpha=80 表示 50% 透明。
    PrimaryColour=&H00FFFFFF（白字）、OutlineColour=&H00000000（黑描边）。
    """
    return (
        f"FontName={font},"
        f"FontSize={font_size},"
        f"PrimaryColour=&H00FFFFFF,"
        f"OutlineColour=&H00000000,"
        f"BackColour=&H{gray_alpha}808080,"  # AABBGGRR → 80=50%透明 + 灰色
        f"BorderStyle=4,"
        f"Outline=2,"
        f"Alignment=2,"  # bottom-center
        f"MarginV={margin_v}"
    )


def burn(video: str, srt: str, out: str, font: str, font_size: int,
         margin_v: int, crf: int, preset: str) -> None:
    ff = get_ffmpeg()
    if not os.path.exists(video):
        raise FileNotFoundError(video)
    if not os.path.exists(srt):
        raise FileNotFoundError(srt)
    os.makedirs(os.path.dirname(out) or ".", exist_ok=True)

    style = build_style(font, font_size, margin_v)
    # filter_complex 单引号转义：内部用 ' 需写成 '\''，但 force_style 自己就是单引号串
    vf = f"subtitles={shlex.quote(srt)}:force_style='{style}'"
    cmd = [
        ff, "-y",
        "-i", video,
        "-vf", vf,
        "-c:v", "libx264", "-crf", str(crf), "-preset", preset,
        "-c:a", "copy",
        "-movflags", "+faststart",
        out,
    ]
    print("[burn] " + " ".join(cmd))
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=1800)
    if r.returncode != 0:
        print("STDERR (tail):\n" + (r.stderr or "")[-2000:])
        raise RuntimeError(f"烧录失败 (exit {r.returncode})")
    print(f"[burn] 完成 → {out}")


def main() -> None:
    ap = argparse.ArgumentParser(description="烧录 SRT 字幕到视频（手写体 + 灰底板）")
    ap.add_argument("--video", required=True, help="输入视频路径")
    ap.add_argument("--srt", required=True, help="输入 SRT 字幕路径")
    ap.add_argument("--out", required=True, help="输出 mp4 路径")
    ap.add_argument("--font", default="Bradley Hand", help="手写体字体名（默认 Bradley Hand）")
    ap.add_argument("--font-size", type=int, default=22, help="字幕字号，默认 22")
    ap.add_argument("--margin-v", type=int, default=50, help="字幕下边缘距视频底边像素，默认 50")
    ap.add_argument("--crf", type=int, default=22, help="libx264 CRF，默认 22")
    ap.add_argument("--preset", default="medium", help="libx264 preset")
    args = ap.parse_args()
    burn(args.video, args.srt, args.out, args.font, args.font_size,
         args.margin_v, args.crf, args.preset)


if __name__ == "__main__":
    main()