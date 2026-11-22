#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""验收：轨迹指标 + 成片体检。任一 FAIL 时（--strict）以非零码退出。

重点拦截两类事故：
  1. 防抖后仍有方向反转 / 单帧大跳（画面来回蹭）
  2. 成品无声、尺寸不对、时长对不上（ffmpeg 不报错但交付废片）
"""
import argparse
import json
import os
import subprocess
import sys

import numpy as np
from smooth import metrics

FP = os.environ.get("FFPROBE") or "ffprobe"


def parse_args():
    p = argparse.ArgumentParser(description="人脸跟踪防抖编辑 · 交付验收")
    p.add_argument("--raw", default="", help="防抖前轨迹 npy")
    p.add_argument("--smooth", default="", help="防抖后轨迹 npy")
    p.add_argument("--video", default="", help="成品 mp4")
    p.add_argument("--width", type=int, default=720)
    p.add_argument("--height", type=int, default=1000)
    p.add_argument("--strict", action="store_true", help="有 FAIL 时返回非零退出码")
    return p.parse_args()


def probe_video(path):
    r = subprocess.run([FP, "-v", "error", "-show_entries",
                        "stream=codec_type,width,height,r_frame_rate:format=duration",
                        "-of", "json", path], capture_output=True, text=True, timeout=60)
    info = json.loads(r.stdout)
    streams = info.get("streams", [])
    v = next((s for s in streams if s.get("codec_type") == "video"), {})
    return {
        "width": v.get("width"), "height": v.get("height"),
        "fps": v.get("r_frame_rate", ""),
        "duration": float(info.get("format", {}).get("duration", 0)),
        "has_audio": any(s.get("codec_type") == "audio" for s in streams),
    }


def main():
    a = parse_args()
    checks = []

    def add(name, ok, detail):
        checks.append({"item": name, "ok": bool(ok), "detail": detail})

    meta = {}
    if a.smooth:
        mp = a.smooth[:-4] + ".meta.json" if a.smooth.endswith(".npy") \
            else a.smooth + ".meta.json"
        if os.path.exists(mp):
            meta = json.load(open(mp))

    if a.raw and a.smooth:
        raw = np.load(a.raw).astype(np.int32)
        sm = np.load(a.smooth).astype(np.int32)
        add("轨迹帧数一致", len(raw) == len(sm), f"raw={len(raw)} smooth={len(sm)}")
        ow = int(meta.get("OW", 720))
        xmax = int(meta.get("Wt", 1828) - ow)
        in_range = bool((sm[:, 0] >= 0).all() and (sm[:, 0] <= xmax).all())
        add("裁剪框不越界", in_range, f"x∈[{sm[:,0].min()},{sm[:,0].max()}] 上限 {xmax}")
        mb = metrics(raw[:, 0], raw[:, 0].astype(float))
        ms = metrics(sm[:, 0], sm[:, 0].astype(float))
        add("方向反转为 0", ms["flips"] == 0, f"flips={ms['flips']}（原 {mb['flips']}）")
        add("单帧最大位移 ≤8px", ms["max_step"] <= 8, f"max_step={ms['max_step']}")
        drop = 1 - ms["hf_rms"] / max(mb["hf_rms"], 1e-6)
        add("高频抖动下降 ≥30%", drop >= 0.30, f"hf_rms {mb['hf_rms']} -> {ms['hf_rms']} (-{drop*100:.1f}%)")
        print(f"[metrics] 原始 flips={mb['flips']} hf_rms={mb['hf_rms']} "
              f"max_step={mb['max_step']} travel={mb['travel']}", flush=True)
        print(f"[metrics] 防抖 flips={ms['flips']} hf_rms={ms['hf_rms']} "
              f"max_step={ms['max_step']} travel={ms['travel']} "
              f"lag_p95={ms['lag_p95']}", flush=True)

    if a.video:
        if not os.path.exists(a.video):
            add("成品存在", False, a.video)
        else:
            v = probe_video(a.video)
            add("成品尺寸", (v["width"], v["height"]) == (a.width, a.height),
                f"{v['width']}x{v['height']}（期望 {a.width}x{a.height}）")
            add("成品有音轨", v["has_audio"], f"duration={v['duration']:.2f}s fps={v['fps']}")
            if a.smooth and os.path.exists(a.smooth):
                n = len(np.load(a.smooth))
                fps = float(meta.get("fps", 30.0))
                expect = n / fps
                add("时长与轨迹一致", abs(v["duration"] - expect) < 1.5,
                    f"成品 {v['duration']:.2f}s / 轨迹推算 {expect:.2f}s")

    print("\n=== 验收结果 ===", flush=True)
    for c in checks:
        print(f"  {'PASS' if c['ok'] else 'FAIL'}  {c['item']:<20} {c['detail']}", flush=True)
    failed = [c for c in checks if not c["ok"]]
    print(f"\n合计 {len(checks)} 项，失败 {len(failed)} 项", flush=True)
    if failed and a.strict:
        sys.exit(1)


if __name__ == "__main__":
    main()
