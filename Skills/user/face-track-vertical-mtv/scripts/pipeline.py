#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""一键管线：人脸跟踪 -> 轨迹防抖 -> 竖屏编码 ->（可选）轨迹图 -> 验收。

    python pipeline.py 横屏素材.mp4 -o 竖屏成片.mp4
    python pipeline.py 横屏素材.mp4 --grid --plot --t0 400 --t1 440

所有中间产物写到 --work-dir，可反复调防抖参数而不重跑耗时的跟踪阶段：
    python smooth.py <work>/crop.raw.npy -o <work>/crop.smooth.npy --preset Q3
    python encode.py 横屏素材.mp4 <work>/crop.smooth.npy 新成片.mp4
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
PY = sys.executable
VERSION = "1.0.0"


def parse_args():
    p = argparse.ArgumentParser(description="人脸跟踪防抖竖屏编辑 · 一键管线")
    p.add_argument("src", help="横屏源视频")
    p.add_argument("-o", "--out", default="", help="输出 mp4")
    p.add_argument("--work-dir", default="", help="中间产物目录")
    p.add_argument("--preset", default="Q5", choices=["Q1", "Q2", "Q3", "Q4", "Q5"],
                   help="防抖预设，默认 Q5（实战推荐）")
    p.add_argument("--grid", action="store_true", help="跑 Q1~Q5 网格，自动采用综合最优")
    p.add_argument("--step", type=int, default=10, help="每 N 帧检测一次，默认 10")
    p.add_argument("--max-step", type=int, default=8, help="跟踪每帧最大平移，默认 8")
    p.add_argument("--max-frames", type=int, default=0, help="只处理前 N 帧（0=全片）")
    p.add_argument("--no-cuts", action="store_true", help="禁用场景切点保护")
    p.add_argument("--plot", action="store_true", help="生成红色轨迹对比图 PNG+SVG")
    p.add_argument("--t0", type=float, default=0.0, help="轨迹图起始秒")
    p.add_argument("--t1", type=float, default=0.0, help="轨迹图结束秒（0=全片）")
    p.add_argument("--crf", type=int, default=20, help="编码 crf，默认 20")
    p.add_argument("--width", type=int, default=720)
    p.add_argument("--height", type=int, default=1000)
    p.add_argument("--skip-encode", action="store_true", help="只出轨迹，不编码成片")
    p.add_argument("--skip-verify", action="store_true", help="跳过验收")
    p.add_argument("--audio", default="", help="外部音轨文件")
    return p.parse_args()


def run(script, args):
    cmd = [PY, str(HERE / script)] + [str(x) for x in args]
    print("\n[stage] " + " ".join(cmd), flush=True)
    r = subprocess.run(cmd)
    if r.returncode != 0:
        sys.exit(f"[error] {script} 失败 rc={r.returncode}")


def main():
    a = parse_args()
    src = str(Path(a.src).resolve())
    if not os.path.exists(src):
        sys.exit(f"[error] 源视频不存在: {src}")
    stem = Path(src).stem
    out = str(Path(a.out).resolve()) if a.out else str(
        (Path(src).parent / f"{stem}_竖屏{a.width}x{a.height}_人脸跟踪_防抖.mp4").resolve())
    work = Path(a.work_dir).resolve() if a.work_dir else \
        (Path(out).parent / f"{stem}_face_track_work")
    work.mkdir(parents=True, exist_ok=True)
    raw = work / "crop.raw.npy"
    sm = work / "crop.smooth.npy"

    run("check_env.py", [])
    print(f"[work] {work}\n[out ] {out}", flush=True)

    run("track.py", [src, "-o", raw, "--step", a.step, "--max-step", a.max_step,
                     "--width", a.width, "--height", a.height,
                     "--max-frames", a.max_frames])

    smooth_args = [raw, "-o", sm, "--src", src, "--preset", a.preset]
    if a.grid:
        smooth_args = [raw, "--grid", "--src", src]
    if a.no_cuts:
        smooth_args.append("--no-cuts")
    run("smooth.py", smooth_args)

    if a.grid:
        report = json.load(open(work / "smooth_report.json"))
        tag = report["recommended"].split()[0]
        chosen = work / f"smooth_{tag}.npy"
        shutil.copy(chosen, sm)
        chosen_meta = work / f"smooth_{tag}.meta.json"
        if chosen_meta.exists():
            shutil.copy(chosen_meta, work / "crop.smooth.meta.json")
        print(f"[grid] 采用 {report['recommended']} -> {sm}", flush=True)

    if not a.skip_encode:
        enc = [src, sm, out, "--crf", a.crf, "--width", a.width,
               "--height", a.height]
        if a.max_frames > 0:
            enc += ["--max-frames", a.max_frames]
        if a.audio:
            enc += ["--audio", a.audio]
        run("encode.py", enc)

    if a.plot:
        run("plot_trajectory.py", [raw, sm, "--t0", a.t0, "--t1", a.t1,
                                  "--out-png", work / "trajectory_red.png",
                                  "--out-svg", work / "trajectory_red.svg"])

    if not a.skip_verify:
        v = ["--raw", raw, "--smooth", sm, "--width", a.width,
             "--height", a.height]
        if not a.skip_encode:
            v += ["--video", out]
        run("verify.py", v)

    summary = {
        "skill": "face-track-vertical-mtv", "version": VERSION,
        "src": src, "out": None if a.skip_encode else out,
        "work_dir": str(work), "raw": str(raw), "smooth": str(sm),
        "preset": a.preset, "grid": a.grid, "max_step": a.max_step,
        "width": a.width, "height": a.height,
    }
    with open(work / "pipeline_summary.json", "w") as f:
        json.dump(summary, f, indent=2, ensure_ascii=False)
    print(f"\n[done] 全部完成，中间产物在 {work}", flush=True)


if __name__ == "__main__":
    main()
