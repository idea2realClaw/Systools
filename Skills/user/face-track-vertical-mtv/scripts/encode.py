#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""阶段三 · 合成：ffmpeg pipe 解码 -> numpy 按轨迹逐帧裁剪 -> ffmpeg pipe 编码。

不用 ffmpeg 的 crop=x='if(...)' 表达式：表达式里的逗号会被滤镜解析器当成
滤镜分隔符，直接报 No such filter: '0.000)'。逐帧 numpy 裁剪是标准做法。

保留源音轨（默认取源视频，可用 --audio 指定外部音频）。
"""
import argparse
import json
import os
import subprocess
import sys

import numpy as np

FF = os.environ.get("FFMPEG") or "ffmpeg"
FP = os.environ.get("FFPROBE") or "ffprobe"


def parse_args():
    p = argparse.ArgumentParser(description="按逐帧裁剪轨迹合成竖屏视频")
    p.add_argument("src", help="源视频")
    p.add_argument("coords", help="裁剪轨迹 npy（(N,2)，工作坐标系）")
    p.add_argument("out", help="输出 mp4")
    p.add_argument("--audio", default="", help="外部音轨文件，默认取源视频音轨")
    p.add_argument("--crf", type=int, default=20, help="libx264 crf，默认 20")
    p.add_argument("--preset", default="medium", help="libx264 preset，默认 medium")
    p.add_argument("--width", type=int, default=720, help="输出宽，默认 720")
    p.add_argument("--height", type=int, default=1000, help="输出高，默认 1000")
    p.add_argument("--max-frames", type=int, default=0, help="只编码前 N 帧（0=全部），用于试跑")
    return p.parse_args()


def probe_meta(src):
    """缺 meta.json 时用 cv2 兜底探测源尺寸。"""
    import cv2
    cap = cv2.VideoCapture(src)
    w0 = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    h0 = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    fps = cap.get(cv2.CAP_PROP_FPS) or 25.0
    cap.release()
    return w0, h0, fps


def has_audio(path):
    try:
        p = subprocess.run([FP, "-v", "error", "-select_streams", "a",
                            "-show_entries", "stream=index", "-of", "csv=p=0", path],
                           capture_output=True, text=True, timeout=60)
        return bool(p.stdout.strip())
    except Exception:
        return False


def main():
    a = parse_args()
    for p in (a.src, a.coords):
        if not os.path.exists(p):
            sys.exit(f"[error] 文件不存在: {p}")
    coords = np.load(a.coords).astype(np.int32)
    if coords.ndim != 2 or coords.shape[1] < 2:
        sys.exit("[error] 轨迹应为 (N,2) 数组")
    if a.max_frames > 0:
        coords = coords[:a.max_frames]

    meta_path = a.coords[:-4] + ".meta.json" if a.coords.endswith(".npy") \
        else a.coords + ".meta.json"
    meta = json.load(open(meta_path)) if os.path.exists(meta_path) else {}
    OW, OH = a.width, a.height
    Wt, Ht = meta.get("Wt"), meta.get("Ht")
    fps = float(meta.get("fps", 25.0))
    if not Wt or not Ht:
        w0, h0, fps = probe_meta(a.src)
        Ht = max(h0, OH)
        Wt = int(round(w0 * Ht / h0))

    decode_w, decode_h = int(round(Wt / 2)), int(round(Ht / 2))
    fx, fy = decode_w / Wt, decode_h / Ht
    cw, ch = int(round(OW * fx)), int(round(OH * fy))
    audio = a.audio or a.src
    audio_ok = has_audio(audio)

    print(f"[prep] coord_space={Wt}x{Ht} decode={decode_w}x{decode_h} "
          f"crop_in_decode={cw}x{ch} frames={len(coords)} audio={'OK' if audio_ok else 'NONE'}",
          flush=True)
    if not audio_ok:
        print("[warn] 音源未检测到音频流，输出将是无声视频；"
              "如源片有声，请检查 --audio 或源文件", file=sys.stderr, flush=True)

    os.makedirs(os.path.dirname(os.path.abspath(a.out)) or ".", exist_ok=True)
    cmd1 = [FF, "-loglevel", "error", "-i", a.src,
            "-vf", f"scale={decode_w}:{decode_h}",
            "-f", "rawvideo", "-pix_fmt", "bgr24", "-"]
    if a.max_frames > 0:
        cmd1[5:5] = ["-frames:v", str(a.max_frames)]
    cmd2 = [FF, "-loglevel", "error",
            "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{cw}x{ch}",
            "-r", f"{fps:.3f}", "-i", "-", "-i", audio,
            "-vf", f"scale={OW}:{OH}:flags=lanczos",
            "-map", "0:v", "-map", "1:a?",
            "-c:v", "libx264", "-crf", str(a.crf), "-preset", a.preset,
            "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-ar", "48000", "-ac", "2", "-b:a", "192k",
            "-movflags", "+faststart", "-shortest", "-y", a.out]

    p1 = subprocess.Popen(cmd1, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    p2 = subprocess.Popen(cmd2, stdin=subprocess.PIPE, stderr=subprocess.PIPE)
    frame_bytes = decode_w * decode_h * 3
    fi = 0
    while fi < len(coords):
        raw = p1.stdout.read(frame_bytes)
        if len(raw) < frame_bytes:
            break
        frame = np.frombuffer(raw, dtype=np.uint8).reshape(decode_h, decode_w, 3)
        x0d = int(np.clip(round(coords[fi, 0] * fx), 0, decode_w - cw))
        y0d = int(np.clip(round(coords[fi, 1] * fy), 0, decode_h - ch))
        p2.stdin.write(frame[y0d:y0d + ch, x0d:x0d + cw].tobytes())
        fi += 1
        if fi % 3000 == 0:
            print(f"  encoded {fi}/{len(coords)} frames", flush=True)

    p1.stdout.close()
    p1.terminate()
    try:
        p1.wait(timeout=5)
    except Exception:
        pass
    # 不要提前 close stdin：communicate() 会自己 flush+close，提前关会抛
    # ValueError: flush of closed file，导致脚本非零退出并中断整条管线
    err = p2.communicate(timeout=1800)[1]
    if p2.returncode != 0:
        print("STDERR:", err[-2000:].decode(errors="ignore"), file=sys.stderr)
        sys.exit(f"[error] 编码失败 rc={p2.returncode}")
    print(f"[done] wrote {fi} frames -> {a.out}", flush=True)

    # 交付前体检：尺寸 / 时长 / 音轨，防止「无声 mp4」事故
    try:
        r = subprocess.run([FP, "-v", "error", "-show_entries",
                            "stream=codec_type,width,height:format=duration",
                            "-of", "json", a.out],
                           capture_output=True, text=True, timeout=60)
        info = json.loads(r.stdout)
        streams = info.get("streams", [])
        v = next((s for s in streams if s.get("codec_type") == "video"), {})
        has_a = any(s.get("codec_type") == "audio" for s in streams)
        dur = float(info.get("format", {}).get("duration", 0))
        print(f"[verify] {v.get('width')}x{v.get('height')} "
              f"duration={dur:.2f}s audio={'YES' if has_a else 'NO'}", flush=True)
        if (v.get("width"), v.get("height")) != (OW, OH):
            print("[warn] 输出尺寸与预期不符", file=sys.stderr)
        if audio_ok and not has_a:
            print("[warn] 音源有音频但成品无音轨，请检查！", file=sys.stderr)
    except Exception as e:
        print("[warn] ffprobe 体检跳过:", e, file=sys.stderr)


if __name__ == "__main__":
    main()
