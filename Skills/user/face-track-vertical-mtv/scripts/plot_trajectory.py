#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""诊断：裁剪框横向轨迹对比图（防抖前灰细线 / 防抖后红色粗线 + 偏差带）。

同时输出高分辨率 PNG（主图 + 偏差子图）与可嵌入文档的 SVG。
红色曲线一定画在最上层，避免被原始轨迹盖住看不见。
"""
import argparse
import json
import os
import sys

import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager as fm
from matplotlib.ticker import MultipleLocator

RED = "#E11D2E"
GRAY = "#B4B2A9"


def cn_font():
    for p in ("/System/Library/Fonts/PingFang.ttc",
              "/System/Library/Fonts/Supplemental/Arial Unicode.ttf",
              "/usr/share/fonts/truetype/wqy/wqy-microhei.ttc"):
        if os.path.exists(p):
            return fm.FontProperties(fname=p)
    return fm.FontProperties()


def parse_args():
    p = argparse.ArgumentParser(description="绘制裁剪框横向轨迹对比图")
    p.add_argument("raw", help="防抖前轨迹 npy")
    p.add_argument("smooth", help="防抖后轨迹 npy")
    p.add_argument("--t0", type=float, default=0.0, help="起始秒，默认 0")
    p.add_argument("--t1", type=float, default=0.0, help="结束秒，0=全片")
    p.add_argument("--out-png", default="", help="PNG 输出路径")
    p.add_argument("--out-svg", default="", help="SVG 输出路径")
    p.add_argument("--ds", type=int, default=5, help="SVG 降采样步长（帧），默认 5")
    p.add_argument("--label-before", default="防抖前 · 增强跟随")
    p.add_argument("--label-after", default="防抖后 · Q5（红色）")
    return p.parse_args()


def main():
    a = parse_args()
    for p in (a.raw, a.smooth):
        if not os.path.exists(p):
            sys.exit(f"[error] 文件不存在: {p}")
    A = np.load(a.raw)[:, 0].astype(float)
    B = np.load(a.smooth)[:, 0].astype(float)
    meta_path = a.raw[:-4] + ".meta.json" if a.raw.endswith(".npy") else a.raw + ".meta.json"
    meta = json.load(open(meta_path)) if os.path.exists(meta_path) else {}
    fps = float(meta.get("fps", 30.0))
    n = min(len(A), len(B))
    A, B = A[:n], B[:n]
    T_total = n / fps
    t0 = max(0.0, a.t0)
    t1 = a.t1 if a.t1 > t0 else T_total
    t1 = min(t1, T_total)
    f0, f1 = int(t0 * fps), min(n, int(t1 * fps))
    if f1 - f0 < 10:
        sys.exit("[error] 所选时间段太短或超出片长")
    a0, b0 = A[f0:f1], B[f0:f1]
    t = t0 + np.arange(len(a0)) / fps
    d = a0 - b0

    lo = float(min(a0.min(), b0.min()))
    hi = float(max(a0.max(), b0.max()))
    pad = (hi - lo) * 0.09
    lo, hi = lo - pad, hi + pad

    out_png = a.out_png or os.path.join(os.path.dirname(os.path.abspath(a.raw)),
                                        f"trajectory_{int(t0)}-{int(t1)}_red.png")
    out_svg = a.out_svg or os.path.splitext(out_png)[0] + ".svg"

    # ---------- PNG ----------
    font = cn_font()
    plt.rcParams["axes.unicode_minus"] = False
    fig, (ax, ax2) = plt.subplots(
        2, 1, figsize=(14, 8), dpi=170,
        gridspec_kw={"height_ratios": [3.2, 1], "hspace": 0.08}, facecolor="white")
    fig.subplots_adjust(left=0.075, right=0.985, top=0.88, bottom=0.09)
    ax.plot(t, a0, color=GRAY, lw=1.15, alpha=0.95, label=a.label_before, zorder=2)
    ax.plot(t, b0, color=RED, lw=2.5, label=a.label_after, zorder=4)
    ax.fill_between(t, np.minimum(a0, b0), np.maximum(a0, b0),
                    color=RED, alpha=0.07, lw=0, zorder=1)
    ax.set_xlim(t0, t1)
    ax.set_ylim(lo, hi)
    ax.set_ylabel("裁剪框左上角 X（px）", fontproperties=font, fontsize=11)
    title = f"裁剪框横向轨迹 · {t0:.0f}~{t1:.0f} 秒"
    ax.set_title(title, fontproperties=font, fontsize=16, pad=14,
                 loc="left", fontweight="bold")
    ax.grid(True, color="#E4E7EC", lw=0.8, zorder=0)
    ax.set_axisbelow(True)
    ax.xaxis.set_major_locator(MultipleLocator(5))
    ax.tick_params(axis="x", labelbottom=False, colors="#5A6472")
    ax.tick_params(axis="y", colors="#5A6472")
    for s in ax.spines.values():
        s.set_color("#D6DAE1")
    lg = ax.legend(prop=font, fontsize=11, loc="upper left", frameon=True,
                   framealpha=0.96, edgecolor="#D6DAE1", ncol=2)
    lg.get_texts()[0].set_color("#5C6675")
    lg.get_texts()[1].set_color(RED)
    for ln in lg.get_lines():
        ln.set_linewidth(2.6)

    ax2.fill_between(t, 0, d, color=RED, alpha=0.22, lw=0)
    ax2.plot(t, d, color=RED, lw=1.0, alpha=0.9)
    ax2.axhline(0, color="#9AA4B2", lw=0.9)
    ax2.set_xlim(t0, t1)
    ax2.set_ylabel("偏差\n(前−后)", fontproperties=font, fontsize=9)
    ax2.set_xlabel("时间（秒）", fontproperties=font, fontsize=11)
    ax2.grid(True, color="#E4E7EC", lw=0.8)
    ax2.set_axisbelow(True)
    ax2.xaxis.set_major_locator(MultipleLocator(5))
    ax2.tick_params(colors="#5A6472", labelsize=9)
    for s in ax2.spines.values():
        s.set_color("#D6DAE1")
    os.makedirs(os.path.dirname(os.path.abspath(out_png)) or ".", exist_ok=True)
    fig.savefig(out_png, facecolor="white")
    plt.close(fig)

    # ---------- SVG ----------
    X0, X1, Y0, Y1 = 64.0, 656.0, 62.0, 306.0
    idx = np.arange(0, len(a0), max(1, a.ds))

    def points(vals):
        xs = X0 + (t[idx] - t0) / (t1 - t0) * (X1 - X0)
        ys = Y1 - (vals[idx] - lo) / (hi - lo) * (Y1 - Y0)
        return " ".join(f"{x:.1f},{y:.1f}" for x, y in zip(xs, ys))

    S = ['<svg viewBox="0 0 680 380" width="100%" role="img" '
         'xmlns="http://www.w3.org/2000/svg" font-family="var(--font-sans)">',
         f"<title>{title}</title>",
         "<desc>灰色细线为防抖前轨迹，红色粗线为防抖后轨迹。</desc>",
         '<text x="0" y="18" font-size="15" font-weight="500" '
         'fill="var(--color-text-primary)">%s</text>' % title,
         f'<line x1="0" y1="38" x2="20" y2="38" stroke="{GRAY}" stroke-width="1.6"/>',
         '<text x="26" y="42" font-size="12" fill="var(--color-text-secondary)">%s</text>'
         % a.label_before,
         f'<line x1="158" y1="38" x2="178" y2="38" stroke="{RED}" stroke-width="3"/>',
         '<text x="184" y="42" font-size="12" fill="var(--color-text-secondary)">%s</text>'
         % a.label_after]

    ticks_y = []
    v0 = int(np.ceil(lo / 200.0) * 200)
    for v in range(v0, int(hi) + 1, 200):
        y = Y1 - (v - lo) / (hi - lo) * (Y1 - Y0)
        if Y0 <= y <= Y1:
            ticks_y.append((v, y))
    ticks_x = []
    step_x = max(5, int(round((t1 - t0) / 8 / 5) * 5))
    for tv in range(int(np.ceil(t0 / step_x) * step_x), int(t1) + 1, step_x):
        ticks_x.append((tv, X0 + (tv - t0) / (t1 - t0) * (X1 - X0)))

    S.append('<g stroke="var(--color-border-tertiary)" stroke-width="0.8">')
    for v, y in ticks_y:
        S.append(f'<line x1="{X0}" y1="{y:.1f}" x2="{X1}" y2="{y:.1f}"/>')
    for tv, x in ticks_x:
        S.append(f'<line x1="{x:.1f}" y1="{Y0}" x2="{x:.1f}" y2="{Y1}"/>')
    S.append("</g>")
    S.append(f'<g stroke="var(--color-border-secondary)" stroke-width="1">'
             f'<line x1="{X0}" y1="{Y0}" x2="{X0}" y2="{Y1}"/>'
             f'<line x1="{X0}" y1="{Y1}" x2="{X1}" y2="{Y1}"/></g>')
    S.append('<g font-size="11" fill="var(--color-text-tertiary)" text-anchor="end">')
    for v, y in ticks_y:
        S.append(f'<text x="56" y="{y + 4:.1f}">{v}</text>')
    S.append("</g>")
    S.append('<g font-size="11" fill="var(--color-text-tertiary)" text-anchor="middle">')
    for tv, x in ticks_x:
        S.append(f'<text x="{x:.1f}" y="324">{tv}</text>')
    S.append("</g>")
    S.append('<text x="14" y="184" font-size="11" fill="var(--color-text-tertiary)" '
             'text-anchor="middle" transform="rotate(-90 14 184)">裁剪框 X（px）</text>')
    S.append('<text x="360" y="348" font-size="11" fill="var(--color-text-tertiary)" '
             'text-anchor="middle">时间（秒）</text>')
    S.append('<text x="0" y="372" font-size="11" fill="var(--color-text-tertiary)">'
             '红色粗线画在上层；灰色细线为原始轨迹，两者差距即防抖滤除的抖动。</text>')
    S.append(f'<polyline points="{points(a0)}" fill="none" stroke="{GRAY}" '
             'stroke-width="1.4" stroke-linejoin="round" stroke-linecap="round"/>')
    S.append(f'<polyline points="{points(b0)}" fill="none" stroke="{RED}" '
             'stroke-width="2.8" stroke-linejoin="round" stroke-linecap="round"/>')
    S.append("</svg>")
    with open(out_svg, "w") as f:
        f.write("\n".join(S))

    print(json.dumps({
        "png": out_png, "svg": out_svg,
        "t0": round(t0, 2), "t1": round(t1, 2), "frames": int(f1 - f0),
        "diff_mean": round(float(np.mean(np.abs(d))), 2),
        "diff_p95": round(float(np.percentile(np.abs(d), 95)), 2),
        "diff_max": int(np.max(np.abs(d))),
    }, ensure_ascii=False, indent=2), flush=True)


if __name__ == "__main__":
    main()
