#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""阶段二 · 防抖：对逐帧裁剪轨迹做零相位平滑 + 运动学限幅（独立后处理，不改跟踪器/编码器）。

管线（对 x、y 两列分别执行）：
  ① 场景切点保护：切点附近 ±half 帧把目标冻结到切点前的值，余弦窗缓入缓出
  ② 零相位平滑：高斯对称卷积 或 Savitzky-Golay(mode=interp)，对称核 => 无相位延迟
  ③ 微动抑制：默认用「速度死区」，目标曲线保持连续；位置量化 D>0 才启用滞回量化
  ④ 速度/加速度限幅跟随：v_target = clip(dist/T, ±V)，|v_target|<v_dead 归零，
     dv 限幅 ±A => S 曲线起步/刹车，无过冲、无阶梯微蹭
  ⑤ 首帧 clamp + 边界 clamp，输出 crop.smooth.npy / 指标报告

经验（勿改）：位置死区 D>0 会制造 33~53 次方向反转；SG 边界外推会让首帧跳 -15px。
默认预设 Q5 = 高斯 sigma=21 / V=8 / A=0.8 / T=10 / v_dead=0.2 / D=0（按 30fps 标定）。
60fps 素材用 F60 = sigma=50 / V=6 / A=0.4 / T=15 / v_dead=0.15，
并配 --half-cut 24（选 F60 时自动生效），否则平滑时间窗腰斩、速度上限翻倍。
"""
import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path

import numpy as np
from scipy.signal import savgol_filter

FF = os.environ.get("FFMPEG") or "ffmpeg"
HALF_CUT = 12
SCENE_THR = 0.35
VERSION = "1.1.0"

BASE = dict(mode="gauss", sigma=9, sg_win=31, sg_poly=2,
            D=0, V=8, A=0.8, T=10, v_dead=0.20)
PRESETS = {
    "Q1": ("基准", dict(BASE)),
    "Q2": ("更稳", dict(BASE, sigma=15, A=0.6, T=12, v_dead=0.30)),
    "Q3": ("更跟手", dict(BASE, sigma=6, V=10, A=1.0, T=8, v_dead=0.10)),
    "Q4": ("SG对照", dict(BASE, mode="sg")),
    "Q5": ("强平滑·推荐", dict(BASE, sigma=21)),
    # 2026-11-08《How To Write A Song Without You》MV（1080p60 / 11847 帧）网格实测最优
    "F60": ("60fps 强平滑·推荐", dict(BASE, sigma=50, V=6, A=0.4, T=15, v_dead=0.15)),
}
FLOAT_KEYS = ("sigma", "sg_win", "sg_poly", "D", "V", "A", "T", "v_dead")


def zero_phase_smooth(x, cfg):
    """对称核平滑，离线可用未来帧，零相位延迟。"""
    n = len(x)
    if cfg["mode"] == "sg":
        w = int(cfg["sg_win"])
        if w % 2 == 0:
            w += 1
        w = min(w, (n // 2) * 2 - 1)
        w = max(3, w)
        return savgol_filter(x, w, int(cfg["sg_poly"]), mode="interp")
    sigma = max(float(cfg["sigma"]), 0.5)
    k = int(6 * sigma + 1)
    if k % 2 == 0:
        k += 1
    t = np.arange(k) - (k - 1) / 2.0
    ker = np.exp(-0.5 * (t / sigma) ** 2)
    ker /= ker.sum()
    pad = k // 2
    return np.convolve(np.pad(x, (pad, pad), mode="edge"), ker, mode="valid")


def apply_cut_protection(q, cuts, half):
    """切点附近冻结目标，余弦窗缓入缓出，防跨镜瞬移。"""
    if not cuts:
        return q
    q = q.copy()
    for c in cuts:
        s, e = max(0, c - half), min(len(q), c + half)
        if e <= s + 1:
            continue
        anchor = q[s]
        for i in range(s, e):
            u = (i - s) / float(e - s)
            w = 0.5 - 0.5 * np.cos(2 * np.pi * u)
            q[i] = (1 - w) * q[i] + w * anchor
    return q


def deadband(sm, D):
    """位置滞回量化。D=0 时不要调用：阶梯会引起 1px 来回蹭。"""
    q = np.empty_like(sm)
    held = sm[0]
    q[0] = held
    for i in range(1, len(sm)):
        if abs(sm[i] - held) >= D:
            held = sm[i]
        q[i] = held
    return q


def follow(q, cfg, lo, hi):
    """速度/加速度限幅跟随：连续目标 + 速度死区 => S 曲线，无瞬移无过冲。"""
    x = float(np.clip(q[0], lo, hi))  # 首帧也要 clamp，否则 SG 边界外推造成首帧跳变
    v = 0.0
    V, A, T = float(cfg["V"]), float(cfg["A"]), float(cfg["T"])
    v_dead = float(cfg["v_dead"])
    out = np.empty(len(q), dtype=np.int32)
    out[0] = int(round(x))
    for i in range(1, len(q)):
        v_target = float(np.clip((float(q[i]) - x) / T, -V, V))
        if abs(v_target) < v_dead:
            v_target = 0.0
        v += float(np.clip(v_target - v, -A, A))
        x += v
        if x <= lo:
            x, v = float(lo), 0.0
        elif x >= hi:
            x, v = float(hi), 0.0
        out[i] = int(round(x))
    return out


def metrics(x, target, k=31):
    """抖动/滞后指标：越小越稳；flips 必须为 0。"""
    xf = x.astype(float)
    d1 = np.diff(xf)
    d2 = np.diff(d1)
    flips = int(((np.sign(d1)[1:] * np.sign(d1)[:-1]) < 0).sum())
    sm = np.convolve(xf, np.ones(k) / k, mode="valid")
    hf = xf[k // 2: k // 2 + len(sm)] - sm
    lag = np.abs(xf - target)
    return {
        "d1_mean": round(float(np.abs(d1).mean()), 3),
        "max_step": int(np.abs(d1).max()),
        "d2_p95": round(float(np.percentile(np.abs(d2), 95)), 3),
        "d2_max": int(np.abs(d2).max()),
        "flips": flips,
        "hf_rms": round(float(np.sqrt((hf ** 2).mean())), 3),
        "hf_max": round(float(np.abs(hf).max()), 2),
        "lag_mean": round(float(lag.mean()), 2),
        "lag_p95": round(float(np.percentile(lag, 95)), 2),
        "lag_max": round(float(lag.max()), 2),
        "travel": int(np.abs(d1).sum()),
    }


def load_scene_cuts(src, fps, n_frames, thr=SCENE_THR, half_merge=30):
    """ffmpeg scene 滤镜找切点，合并相邻切点。"""
    if not src or not os.path.exists(src):
        return [], "未提供源视频，切点保护跳过"
    try:
        cmd = [FF, "-hide_banner", "-i", src,
               "-filter:v", f"select=gt(scene\\,{thr}),showinfo", "-f", "null", "-"]
        p = subprocess.run(cmd, stderr=subprocess.PIPE, stdout=subprocess.DEVNULL,
                           text=True, timeout=900)
        raw = [round(float(t) * fps) for t in re.findall(r"pts_time:([\d.]+)", p.stderr)]
        f = sorted(set(x for x in raw if 30 < x < n_frames - 30))
        merged = []
        for x in f:
            if not merged or x - merged[-1] > half_merge:
                merged.append(int(x))
        return merged, f"切点 {len(merged)} 个"
    except Exception as e:
        return [], f"切点检测失败: {type(e).__name__}: {e}"


def smooth_array(raw, cfg, cuts, x_max, y_max, half_cut=HALF_CUT):
    """对 (N,2) 逐列平滑，返回 (结果数组, 横向指标)。"""
    cols, target_x = [], None
    for j, hi in enumerate((x_max, y_max)):
        x = raw[:, j].astype(float)
        sm = zero_phase_smooth(x, cfg)
        if j == 0:
            target_x = sm
        q = deadband(sm.copy(), float(cfg["D"])) if float(cfg["D"]) > 0 else sm.copy()
        if cuts:
            q = apply_cut_protection(q, cuts, half_cut)
        cols.append(follow(q, cfg, 0, hi))
    return np.stack(cols, axis=1).astype(np.int32), metrics(cols[0], target_x)


def score(m):
    """综合分：抖动低 + 滞后小，越小越好。"""
    return (m["hf_rms"] / 3.0 + m["d2_p95"] / 2.0 + m["flips"] / 20.0
            + m["lag_max"] / 60.0 + max(0, m["lag_max"] - 80) / 20.0)


def print_row(name, m):
    print(f"{name:<16}{m['flips']:>6}{m['d2_p95']:>9}{m['d2_max']:>8}"
          f"{m['hf_rms']:>9}{m['hf_max']:>9}{m['max_step']:>7}"
          f"{m['lag_mean']:>10}{m['lag_max']:>10}{m['travel']:>9}", flush=True)


def parse_args():
    p = argparse.ArgumentParser(description="裁剪框轨迹防抖（零相位平滑 + 运动学限幅）")
    p.add_argument("raw", help="跟踪阶段输出的 crop.cmd.npy / *.crop.raw.npy")
    p.add_argument("-o", "--out", default="", help="输出 npy，默认 <raw名>.crop.smooth.npy")
    p.add_argument("--src", default=os.environ.get("SMOOTH_SRC", ""),
                   help="源视频，用于场景切点保护；不给则跳过")
    p.add_argument("--preset", default="Q5", choices=list(PRESETS) + ["custom"],
                   help="防抖预设，默认 Q5（强平滑，实战推荐）")
    p.add_argument("--grid", action="store_true", help="跑全部预设（Q1~Q5 + F60）参数网格并自动推荐，不写单一输出")
    p.add_argument("--no-cuts", action="store_true", help="禁用场景切点保护")
    p.add_argument("--half-cut", type=int, default=None,
                   help="切点冻结半窗（帧），默认 12；F60 预设自动用 24（等效 0.4s）")
    p.add_argument("--report", default="", help="指标报告 json 路径")
    for k in FLOAT_KEYS:
        p.add_argument("--" + k.replace("_", "-"), type=float, default=None, help=f"覆盖 {k}")
    p.add_argument("--mode", default=None, choices=["gauss", "sg"], help="覆盖平滑核")
    return p.parse_args()


def main():
    a = parse_args()
    if not os.path.exists(a.raw):
        sys.exit(f"[error] 轨迹文件不存在: {a.raw}")
    raw = np.load(a.raw).astype(np.int32)
    if raw.ndim != 2 or raw.shape[1] < 2:
        sys.exit("[error] 轨迹应为 (N,2) 数组")
    meta_path = a.raw[:-4] + ".meta.json" if a.raw.endswith(".npy") else a.raw + ".meta.json"
    meta = json.load(open(meta_path)) if os.path.exists(meta_path) else {}
    ow = int(meta.get("OW", 720))
    oh = int(meta.get("OH", 1000))
    x_max = int(meta.get("Wt", 1828) - ow)
    y_max = int(meta.get("Ht", 1000) - oh)
    fps = float(meta.get("fps", 30.0))
    base_dir = os.path.dirname(os.path.abspath(a.raw))

    cfg = dict(BASE if a.preset == "custom" else PRESETS[a.preset][1])
    for k in FLOAT_KEYS:
        v = getattr(a, k)
        if v is not None:
            cfg[k] = v
    if a.mode:
        cfg["mode"] = a.mode

    half = a.half_cut if a.half_cut is not None else (24 if a.preset == "F60" else HALF_CUT)
    cuts, cut_note = ([], "切点保护已禁用") if a.no_cuts else \
        load_scene_cuts(a.src, fps, len(raw))
    print(f"[prep] frames={len(raw)} x_max={x_max} y_max={y_max} preset={a.preset} "
          f"half_cut={half} fps_meta={fps} {cut_note}", flush=True)
    print(f"{'参数组':<16}{'反转':>6}{'d2_P95':>9}{'d2_max':>8}{'hf_RMS':>9}"
          f"{'hf_max':>9}{'max步':>7}{'滞后均值':>10}{'滞后max':>10}{'行程':>9}", flush=True)

    base = metrics(raw[:, 0], raw[:, 0].astype(float))
    print_row("原始(未防抖)", base)
    results = {}
    if a.grid:
        cfgs = [(f"{k} {v[0]}", v[1]) for k, v in PRESETS.items()]
        out_path = ""
    else:
        cfgs = [(f"{a.preset} {PRESETS.get(a.preset, ('自定义',))[0]}", cfg)]
        out_path = a.out or os.path.join(base_dir, "crop.smooth.npy")

    for name, c in cfgs:
        arr, m = smooth_array(raw, c, cuts, x_max, y_max, half)
        results[name] = {"cfg": c, "metrics": m}
        print_row(name, m)
        tag = name.split()[0]
        p = os.path.join(base_dir, f"smooth_{tag}.npy") if a.grid else out_path
        np.save(p, arr)
        with open(p[:-4] + ".meta.json", "w") as f:
            json.dump({**meta, "stage": "smooth", "smooth_version": VERSION,
                       "smooth_cfg": c}, f, indent=2, ensure_ascii=False)

    ranked = sorted(results.items(), key=lambda kv: score(kv[1]["metrics"]))
    best_name, best = ranked[0]
    print("\n=== 综合排序（抖动低 + 滞后小）===", flush=True)
    for name, d in ranked:
        print(f"  {name:<16} score={score(d['metrics']):.3f}  "
              f"hf_rms={d['metrics']['hf_rms']}  lag_max={d['metrics']['lag_max']}", flush=True)
    print(f"\n[推荐] {best_name}  cfg={best['cfg']}", flush=True)

    report = {"base": base, "grid": results, "recommended": best_name,
              "recommended_cfg": best["cfg"], "cuts": cuts, "cut_note": cut_note}
    report_path = a.report or os.path.join(base_dir, "smooth_report.json")
    with open(report_path, "w") as f:
        json.dump(report, f, indent=2, ensure_ascii=False)
    print(f"[report] {report_path}", flush=True)
    if out_path:
        print(f"[out] {out_path}", flush=True)


if __name__ == "__main__":
    main()
