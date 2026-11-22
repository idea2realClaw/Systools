#!/usr/bin/env python3
"""把 SRT 字幕转换为"永不溢出屏幕宽度"的 ASS。

核心规则（满足用户要求）：
1. 不直接用 ASR 文本 —— SRT 文本已是按语义校对修订后的版本。
2. 烧录时若一句话太长、超出视频宽度：先减小字号；
3. 若已降到最小字号仍放不下，则拆成多行；绝不超出屏幕宽度。

实现：用 PIL 以真实字体测量每行像素宽度，从基准字号向下逐级尝试，
      选"能放下且行数最少"的最大字号；兜底用最小字号 + 折行。
      输出 ASS（PlayRes 与视频像素一致），行内用 \\fs 控制字号、\\N 折行。
"""
from __future__ import annotations
import os
import re
import sys

import PIL
from PIL import ImageFont  # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from scripts.ffmpeg_util import get_ffmpeg  # noqa: E402
from scripts.burn_subtitles import build_style  # noqa: E402

FONT_PATH = "/System/Library/Fonts/Supplemental/Songti.ttc"
FONT_INDEX = 0  # Songti SC 常规
VIDEO_W = 1080
VIDEO_H = 1920
MARGIN_X = 40          # 左右安全边距(px)
MARGIN_BOTTOM = 50     # 字幕距底(px)：字幕下边缘到视频底边固定留 50px 安全空间
BASE_FS = 46           # 基准字号(px)
MIN_FS = 24            # 最小字号(px)
FS_STEP = 2
MAX_LINES = 3          # 优选的最大行数(超出则继续缩字号)
SCALE_SAFE = 0.96      # 测量安全系数(防 libass 度量偏差)


def srt_time_to_sec(t: str) -> float:
    h, m, rest = t.strip().split(":")
    s, ms = rest.split(",")
    return int(h) * 3600 + int(m) * 60 + int(s) + int(ms) / 1000.0


def sec_to_ass(sec: float) -> str:
    h = int(sec // 3600); m = int(sec % 3600 // 60); s = sec % 60
    return f"{h:d}:{m:02d}:{s:05.2f}".replace(".", ".")


def parse_srt(path: str):
    txt = open(path, encoding="utf-8").read().strip()
    blocks = re.split(r"\n\s*\n", txt)
    out = []
    for b in blocks:
        lines = [l for l in b.splitlines() if l.strip()]
        if len(lines) < 3:
            continue
        times = re.match(r"(\d+:\d+:\d+,\d+)\s*-->\s*(\d+:\d+:\d+,\d+)", lines[1])
        if not times:
            continue
        body = "\n".join(lines[2:])
        out.append((srt_time_to_sec(times.group(1)),
                    srt_time_to_sec(times.group(2)),
                    body.replace("\r", "")))
    return out


def wrap_text(font: ImageFont.FreeTypeFont, text: str, max_w: int):
    """贪心折行：尽量在标点处断开，返回各行字符串。"""
    lines, cur = [], ""
    for ch in text:
        if ch == "\n":
            lines.append(cur); cur = ""; continue
        cand = cur + ch
        if font.getlength(cand) > max_w and cur:
            # 尝试回退到最近标点处断行
            cut = -1
            for i in range(len(cur) - 1, max(len(cur) - 4, -1), -1):
                if cur[i] in "，。！？；：、,.;:!?":
                    cut = i + 1
                    break
            if cut > 0:
                lines.append(cur[:cut]); cur = cur[cut:] + ch
            else:
                lines.append(cur); cur = ch
        else:
            cur = cand
    if cur:
        lines.append(cur)
    return lines


def fit_line(text: str, font_getter, max_w: int):
    """返回 (fontsize, [lines])。"""
    best = None
    for fs in range(BASE_FS, MIN_FS - 1, -FS_STEP):
        font = font_getter(fs)
        lines = wrap_text(font, text, max_w)
        if len(lines) <= MAX_LINES:
            return fs, lines
        best = (fs, lines)  # 记录最小字号兜底
    # 最小字号仍超 MAX_LINES：按最小字号折更多行
    fs = MIN_FS
    font = font_getter(fs)
    lines = wrap_text(font, text, max_w)
    return fs, lines


def main():
    ap = argparse = __import__("argparse").ArgumentParser()
    ap.add_argument("--srt", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--font", default=FONT_PATH)
    ap.add_argument("--font-index", type=int, default=FONT_INDEX)
    ap.add_argument("--video-w", type=int, default=VIDEO_W)
    ap.add_argument("--video-h", type=int, default=VIDEO_H)
    ap.add_argument("--margin-x", type=int, default=MARGIN_X)
    ap.add_argument("--margin-bottom", type=int, default=MARGIN_BOTTOM)
    args = ap.parse_args()

    max_w = int((args.video_w - 2 * args.margin_x) * SCALE_SAFE)

    def font_getter(size):
        return ImageFont.truetype(args.font, size, index=args.font_index)

    sub = parse_srt(args.srt)
    style = build_style("Songti SC", BASE_FS, args.margin_bottom)

    dialogs = []
    for i, (st, en, body) in enumerate(sub, 1):
        fs, lines = fit_line(body, font_getter, max_w)
        text = "{\\fs%d}%s" % (fs, "\\N".join(lines))
        dialogs.append(
            f"Dialogue: 0,{sec_to_ass(st)},{sec_to_ass(en)},Default,,0,0,0,,{text}"
        )

    ass = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {args.video_w}
PlayResY: {args.video_h}
WrapStyle: 2

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,{style.replace('FontSize='+str(BASE_FS), 'FontSize='+str(BASE_FS))}

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    # 把 ForceStyle 的字段塞进 Style 行
    # build_style 返回的是 FontName=..,FontSize=..,... 形式，转成 ASS Style 列。
    # 注意 ASS Style 列顺序：PrimaryColour, SecondaryColour, OutlineColour, BackColour。
    def style_to_cols(s: str):
        d = {}
        for kv in s.split(","):
            k, v = kv.split("=", 1)
            d[k.strip()] = v
        return (d.get("FontName", "Songti SC"),
                d.get("FontSize", str(BASE_FS)),
                d.get("PrimaryColour", "&H00FFFFFF"),
                "&H00000000",                       # SecondaryColour（卡拉OK 备用）
                d.get("OutlineColour", "&H00000000"), # 描边 = 黑
                d.get("BackColour", "&H80808080"),   # 灰底框
                d.get("Bold", "0"),
                d.get("Italic", "0"),
                d.get("Underline", "0"),
                d.get("StrikeOut", "0"),
                d.get("ScaleX", "100"),
                d.get("ScaleY", "100"),
                d.get("Spacing", "0"),
                d.get("Angle", "0"),
                d.get("BorderStyle", "4"),
                d.get("Outline", "2"),
                d.get("Shadow", "0"),
                d.get("Alignment", "2"),
                str(args.margin_x), str(args.margin_x), str(args.margin_bottom), "1")

    cols = style_to_cols(style)
    style_line = "Style: Default," + ",".join(cols)
    ass = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {args.video_w}
PlayResY: {args.video_h}
WrapStyle: 2

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
{style_line}

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    ass += "\n".join(dialogs) + "\n"

    open(args.out, "w", encoding="utf-8").write(ass)
    print(f"[fit] {len(dialogs)} 条字幕 -> {args.out} (max_w={max_w}px)")


if __name__ == "__main__":
    main()
