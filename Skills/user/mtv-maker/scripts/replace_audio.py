"""替换视频音轨，可选 adelay 后推对齐烧录字幕的人声起点。

典型用途：已有卡拉OK画面（字幕烧录）+ 想换 Garth Brooks 原唱音轨。
视频流 copy 保留烧录字幕不被重编码；音轨按需后推让演唱起点对齐
画面里歌词/演唱指示点（卡拉OK 高亮变色的那一帧）。

用法：
  # 简单换音轨
  python3 scripts/replace_audio.py --video in.mp4 --audio in.mp3 --out out.mp4

  # 把音轨后推 6.45s 对齐到视频第 685 帧 A 字变黄
  python3 scripts/replace_audio.py --video in.mp4 --audio in.mp3 --out out.mp4 \\
      --delay-ms 6450

  # 短于视频的音轨裁切；短于视频的视频会循环到歌曲长度
  python3 scripts/replace_audio.py --video in.mp4 --audio in.mp3 --out out.mp4 \\
      --loop-video --delay-ms 5130
"""
from __future__ import annotations
import argparse
import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from scripts.ffmpeg_util import get_ffmpeg, get_duration  # noqa: E402


def replace(video: str, audio: str, out: str, delay_ms: int,
            video_mode: str, audio_br: str, loop_video: bool) -> None:
    """video_mode: 'copy'（保留烧录字幕）/ 'reencode'（重编码）。"""
    ff = get_ffmpeg()
    if not os.path.exists(video):
        raise FileNotFoundError(video)
    if not os.path.exists(audio):
        raise FileNotFoundError(audio)
    os.makedirs(os.path.dirname(out) or ".", exist_ok=True)

    cmd = [ff, "-y"]
    if loop_video:
        cmd += ["-stream_loop", "-1", "-i", video]
    else:
        cmd += ["-i", video]
    cmd += ["-i", audio]

    cmd += ["-map", "0:v:0", "-map", "1:a:0"]
    if video_mode == "copy":
        cmd += ["-c:v", "copy"]
    else:
        cmd += ["-c:v", "libx264", "-crf", "22", "-preset", "medium"]
    cmd += ["-c:a", "aac", "-b:a", audio_br]
    if delay_ms > 0:
        cmd += ["-af", f"adelay={delay_ms}:all=1"]
    cmd += ["-shortest", "-movflags", "+faststart", out]

    print("[replace-audio] " + " ".join(cmd))
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=3600)
    if r.returncode != 0:
        print("STDERR (tail):\n" + (r.stderr or "")[-2000:])
        raise RuntimeError(f"混流失败 (exit {r.returncode})")

    # 打印时长
    d = get_duration(ff, out)
    print(f"[replace-audio] 完成 → {out}  (duration {d:.2f}s)")


def main() -> None:
    ap = argparse.ArgumentParser(description="替换视频音轨 + 可选后推对齐")
    ap.add_argument("--video", required=True)
    ap.add_argument("--audio", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--delay-ms", type=int, default=0,
                    help="音轨后推毫秒数（默认 0 = 不延迟）")
    ap.add_argument("--video-mode", choices=["copy", "reencode"], default="copy",
                    help="视频流是否重编码（copy 保留烧录字幕）")
    ap.add_argument("--audio-br", default="192k", help="AAC 比特率")
    ap.add_argument("--loop-video", action="store_true",
                    help="视频短于音轨时循环视频（默认按较短者裁切）")
    args = ap.parse_args()
    replace(args.video, args.audio, args.out, args.delay_ms,
            args.video_mode, args.audio_br, args.loop_video)


if __name__ == "__main__":
    main()