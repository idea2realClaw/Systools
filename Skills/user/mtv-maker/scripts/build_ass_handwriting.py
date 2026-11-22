#!/usr/bin/env python3
"""手写体 / 彩色歌词字幕 ASS 生成器（mtv-maker 模式 D）。

沿用本 skill 的硬性规范（测宽 → 逐级缩字号 → 按词折行、永不超宽、
Alignment=2 底部居中、BorderStyle=4 半透明挡板、ASS 时间戳 2 位小数），
但字体名、字体文件、主色、画幅、字号、底边距全部可参数化，解决
``fit_subtitles.py`` 把 Fontname 写死 ``Songti SC`` 的问题。

默认输出横屏 1920x1080 / 72px / 白色 / MarginV=50（与原规范一致）。
竖屏橘色示例：
  build_ass_handwriting.py --srt lyrics.srt --out lyrics.ass \
    --video-w 720 --video-h 1000 --font-size 44 --margin-bottom 60 \
    --color '&H00008CFF'

ASS 颜色格式是 &HAABBGGRR（BGR 序），白 &H00FFFFFF、橘 &H00008CFF。
"""
from __future__ import annotations
import argparse
import re
from PIL import ImageFont

FONT_NAME = "Bradley Hand"
FONT_PATH = "/System/Library/Fonts/Supplemental/Bradley Hand Bold.ttf"
BASE_FS = 72            # 横屏默认：max(24, round(1080/15))
MIN_FS = 24
FS_STEP = 2
MAX_LINES = 3
MARGIN_X = 40
SCALE_SAFE = 0.96
WHITE = "&H00FFFFFF"    # ASS = &HAABBGGRR，默认白色
ORANGE = "&H00008CFF"   # 橘色 RGB(255,140,0) #FF8C00
OUTLINE = "&H00000000"  # 黑描边
BACKPLATE = "&H80808080"  # 半透明灰挡板（skill 规范）


def srt_time_to_sec(t: str) -> float:
    h, m, rest = t.strip().split(":")
    s, ms = rest.split(",")
    return int(h) * 3600 + int(m) * 60 + int(s) + int(ms) / 1000.0


def sec_to_ass(sec: float) -> str:
    h = int(sec // 3600)
    m = int(sec % 3600 // 60)
    s = sec % 60
    return f"{h:d}:{m:02d}:{s:05.2f}"


def parse_srt(path: str):
    txt = open(path, encoding="utf-8").read().strip()
    out = []
    for b in re.split(r"\n\s*\n", txt):
        lines = [l for l in b.splitlines() if l.strip()]
        if len(lines) < 3:
            continue
        m = re.match(r"(\d+:\d+:\d+,\d+)\s*-->\s*(\d+:\d+:\d+,\d+)", lines[1])
        if not m:
            continue
        out.append((srt_time_to_sec(m.group(1)),
                    srt_time_to_sec(m.group(2)),
                    "\n".join(lines[2:]).replace("\r", "")))
    return out


def wrap_words(font, text: str, max_w: int):
    words = text.replace("\n", " ").split()
    lines, cur = [], ""
    for w in words:
        cand = (cur + " " + w).strip()
        if font.getlength(cand) > max_w and cur:
            lines.append(cur)
            cur = w
        else:
            cur = cand
    if cur:
        lines.append(cur)
    return lines


def fit_line(text, font_getter, max_w, base_fs):
    best = None
    fs = base_fs
    while fs >= MIN_FS:
        lines = wrap_words(font_getter(fs), text, max_w)
        best = (fs, lines)
        if len(lines) <= MAX_LINES:
            return fs, lines
        fs -= FS_STEP
    return best


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--srt", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--video-w", type=int, default=1920)
    ap.add_argument("--video-h", type=int, default=1080)
    ap.add_argument("--font-size", type=int, default=BASE_FS)
    ap.add_argument("--margin-bottom", type=int, default=50)
    ap.add_argument("--color", default=WHITE)
    ap.add_argument("--font-name", default=FONT_NAME)
    ap.add_argument("--font-path", default=FONT_PATH)
    a = ap.parse_args()

    max_w = int((a.video_w - 2 * MARGIN_X) * SCALE_SAFE)

    def font_getter(size):
        return ImageFont.truetype(a.font_path, size)

    subs = parse_srt(a.srt)
    dialogs, fs_stat, line_stat = [], [], []
    for st, en, body in subs:
        fs, lines = fit_line(body, font_getter, max_w, a.font_size)
        fs_stat.append(fs)
        line_stat.append(len(lines))
        # \N 折行；行内显式字号保证不被 Style 覆盖
        text = "{\\fs%d}%s" % (fs, "\\N".join(lines))
        dialogs.append("Dialogue: 0,%s,%s,Default,,0,0,0,,%s"
                       % (sec_to_ass(st), sec_to_ass(en), text))

    ass = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {a.video_w}
PlayResY: {a.video_h}
WrapStyle: 2
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,{a.font_name},{a.font_size},{a.color},&H00000000,{OUTLINE},{BACKPLATE},0,0,0,0,100,100,0,0,4,2.5,0,2,{MARGIN_X},{MARGIN_X},{a.margin_bottom},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    ass += "\n".join(dialogs) + "\n"
    open(a.out, "w", encoding="utf-8").write(ass)
    print(f"[ass] {len(dialogs)} 条 -> {a.out}")
    print(f"[ass] PlayRes={a.video_w}x{a.video_h} 基准字号={a.font_size} "
          f"实际 {min(fs_stat)}~{max(fs_stat)} max_w={max_w}px "
          f"MarginV={a.margin_bottom} 颜色={a.color}")
    print(f"[ass] 折行分布：1行 {line_stat.count(1)} 条 / 2行 {line_stat.count(2)} 条")
    for i, (st, en, body) in enumerate(subs[:3], 1):
        print(f"  {i}. {st:.2f}-{en:.2f}  {body[:60]}")


if __name__ == "__main__":
    main()
