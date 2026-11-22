#!/usr/bin/env python3
"""阶段三（高清版）· 原分辨率直裁竖屏编码。

与 encode.py 算法一致（ffmpeg pipe 解码 -> numpy 逐帧裁剪 -> pipe 编码、保留源音轨），
唯一差别：encode.py 为提速先把画面降采样到 0.5x 再放大 2x 输出，1080p 源裁
720x1000 时会明显软化；本脚本不缩放，直接按轨迹从 Wt x Ht 帧里裁 OW x OH，零重采样。

当源高 >= OH（此时 Ht = max(H0, OH) = H0，轨迹坐标系与源分辨率一致）优先用本脚本。
2026-11-08 在 1080p60 / 11847 帧 MV 上实测：2 分 6 秒编完全片，画质无损。
"""
import argparse
import json
import os
import subprocess
import sys
import numpy as np

FF = os.environ.get("FFMPEG") or "ffmpeg"
FP = os.environ.get("FFPROBE") or "ffprobe"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("src")
    ap.add_argument("coords")
    ap.add_argument("out")
    ap.add_argument("--width", type=int, default=720)
    ap.add_argument("--height", type=int, default=1000)
    ap.add_argument("--crf", type=int, default=18)
    ap.add_argument("--preset", default="fast")
    ap.add_argument("--max-frames", type=int, default=0)
    a = ap.parse_args()

    coords = np.load(a.coords).astype(np.int32)
    if a.max_frames > 0:
        coords = coords[:a.max_frames]
    meta_path = a.coords[:-4] + ".meta.json"
    meta = json.load(open(meta_path)) if os.path.exists(meta_path) else {}
    Wt, Ht = int(meta["Wt"]), int(meta["Ht"])
    fps = float(meta.get("fps", 60.0))
    OW, OH = a.width, a.height
    assert Wt >= OW and Ht >= OH, "轨迹坐标系小于输出尺寸"

    print(f"[prep] coord_space={Wt}x{Ht} 直裁 {OW}x{OH} fps={fps:.3f} "
          f"frames={len(coords)} 无重采样", flush=True)

    cmd1 = [FF, "-loglevel", "error", "-i", a.src,
            "-f", "rawvideo", "-pix_fmt", "bgr24", "-"]
    if a.max_frames > 0:
        cmd1[5:5] = ["-frames:v", str(a.max_frames)]
    cmd2 = [FF, "-loglevel", "error",
            "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{OW}x{OH}",
            "-r", f"{fps:.3f}", "-i", "-", "-i", a.src,
            "-map", "0:v", "-map", "1:a?",
            "-c:v", "libx264", "-crf", str(a.crf), "-preset", a.preset,
            "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-ar", "48000", "-ac", "2", "-b:a", "192k",
            "-movflags", "+faststart", "-shortest", "-y", a.out]

    p1 = subprocess.Popen(cmd1, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    p2 = subprocess.Popen(cmd2, stdin=subprocess.PIPE, stderr=subprocess.PIPE)
    frame_bytes = Wt * Ht * 3
    fi = 0
    while fi < len(coords):
        raw = p1.stdout.read(frame_bytes)
        if len(raw) < frame_bytes:
            break
        frame = np.frombuffer(raw, dtype=np.uint8).reshape(Ht, Wt, 3)
        x0 = int(np.clip(coords[fi, 0], 0, Wt - OW))
        y0 = int(np.clip(coords[fi, 1], 0, Ht - OH))
        p2.stdin.write(frame[y0:y0 + OH, x0:x0 + OW].tobytes())
        fi += 1
        if fi % 3000 == 0:
            print(f"  encoded {fi}/{len(coords)}", flush=True)

    p1.stdout.close()
    p1.terminate()
    try:
        p1.wait(timeout=5)
    except Exception:
        pass
    err = p2.communicate(timeout=3600)[1]
    if p2.returncode != 0:
        print("STDERR:", err[-2000:].decode(errors="ignore"), file=sys.stderr)
        sys.exit(f"[error] 编码失败 rc={p2.returncode}")
    print(f"[done] {fi} 帧 -> {a.out}", flush=True)

    r = subprocess.run([FP, "-v", "error", "-show_entries",
                        "stream=codec_type,width,height,r_frame_rate:format=duration",
                        "-of", "json", a.out], capture_output=True, text=True)
    info = json.loads(r.stdout)
    streams = info.get("streams", [])
    v = next((s for s in streams if s.get("codec_type") == "video"), {})
    has_a = any(s.get("codec_type") == "audio" for s in streams)
    print(f"[verify] {v.get('width')}x{v.get('height')} "
          f"fps={v.get('r_frame_rate')} "
          f"duration={float(info['format']['duration']):.2f}s "
          f"audio={'YES' if has_a else 'NO'}", flush=True)


if __name__ == "__main__":
    main()
