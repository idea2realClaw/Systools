#!/usr/bin/env python3
"""竖屏 720x1000 版片头双卡（沿用 mtv-maker 规范，仅适配画幅与字号）。

1) 简介滚动卡：中文段落左对齐、首行缩进、英文整词不拆、局部圆角半透明暗底。
2) 歌名卡：手写体英文歌名（竖屏折两行）+ 歌手/出处小字，下半部居中。
两张卡只画文字区域的底板，绝不压暗整个画面，不加 fade。
"""
from __future__ import annotations
import argparse
from PIL import Image, ImageDraw, ImageFont

SONGTI = "/System/Library/Fonts/Supplemental/Songti.ttc"
BRADLEY = "/System/Library/Fonts/Supplemental/Bradley Hand Bold.ttf"
BG = (0, 0, 0, 165)


def text_with_outline(draw, xy, text, font, fill=(255, 255, 255),
                      stroke=2, stroke_fill=(0, 0, 0)):
    draw.text(xy, text, font=font, fill=fill,
              stroke_width=stroke, stroke_fill=stroke_fill)


def _tokens(text):
    out, i = [], 0
    while i < len(text):
        c = text[i]
        if c == "\n":
            out.append("\n")
            i += 1
        elif (c.isalnum() and ord(c) < 128) or c in "'’-\u00a0":
            j = i
            while j < len(text) and ((text[j].isalnum() and ord(text[j]) < 128)
                                    or text[j] in "'’-\u00a0"):
                j += 1
            out.append(text[i:j])
            i = j
        else:
            out.append(c)
            i += 1
    return out


def wrap_cjk(draw, text, font, max_w, indent_w=0):
    lines, cur = [], ""
    budget = max_w - indent_w
    for tok in _tokens(text):
        if tok == "\n":
            lines.append(cur)
            cur = ""
            budget = max_w
            continue
        cand = cur + tok
        if draw.textlength(cand, font=font) > budget and cur:
            lines.append(cur)
            cur = tok.lstrip(" ") if tok.startswith(" ") else tok
            budget = max_w
        else:
            cur = cand
    if cur:
        lines.append(cur)
    return lines


def make_intro(W, text, out, font_size=28, card_ratio=0.90):
    font = ImageFont.truetype(SONGTI, font_size, index=0)
    d0 = ImageDraw.Draw(Image.new("RGBA", (10, 10)))
    indent = "\u3000\u3000"
    indent_w = d0.textlength(indent, font=font)
    # 英文专名用不换行空格连成整体，避免「Nick / Jonas」被折行拆开
    text = text.replace("Nick Jonas", "Nick\u00a0Jonas").replace(
        "Power Ballad", "Power\u00a0Ballad")
    card_w = int(W * card_ratio)
    pad_x, pad_y = 30, 26
    lines = wrap_cjk(d0, indent + text, font, card_w - 2 * pad_x, indent_w)
    line_h = int(font_size * 1.55)
    card_h = 2 * pad_y + line_h * len(lines)
    img = Image.new("RGBA", (card_w, card_h), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([0, 0, card_w - 1, card_h - 1], radius=22, fill=BG)
    for i, ln in enumerate(lines):
        text_with_outline(d, (pad_x, pad_y + i * line_h), ln, font, stroke=2)
    img.save(out)
    print(f"[intro] {out}  {card_w}x{card_h}  {len(lines)} 行  字号 {font_size}")
    return card_w, card_h


def make_title(W, title_lines, subtitle, out, card_ratio=0.88, font_size=46):
    card_w = int(W * card_ratio)
    pad_x, pad_y = 30, 28
    max_w = card_w - 2 * pad_x
    size = font_size
    while size > 28:
        font = ImageFont.truetype(BRADLEY, size)
        d0 = ImageDraw.Draw(Image.new("RGBA", (10, 10)))
        if all(d0.textlength(t, font=font) <= max_w for t in title_lines):
            break
        size -= 2
    font = ImageFont.truetype(BRADLEY, size)
    sub_font = ImageFont.truetype(BRADLEY, 24)
    line_h = int(size * 1.25)
    sub_h = 58
    card_h = 2 * pad_y + line_h * len(title_lines) + sub_h
    img = Image.new("RGBA", (card_w, card_h), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([0, 0, card_w - 1, card_h - 1], radius=22, fill=BG)
    for i, ln in enumerate(title_lines):
        tw = d.textlength(ln, font=font)
        text_with_outline(d, ((card_w - tw) / 2, pad_y + i * line_h),
                          ln, font, stroke=2)
    sw = d.textlength(subtitle, font=sub_font)
    text_with_outline(d, ((card_w - sw) / 2, pad_y + line_h * len(title_lines) + 18),
                      subtitle, sub_font, stroke=2)
    img.save(out)
    print(f"[title] {out}  {card_w}x{card_h}  {len(title_lines)} 行  字号 {size}")
    return card_w, card_h


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--video-w", type=int, default=720)
    ap.add_argument("--outdir", default="/tmp/yt-vertical")
    ap.add_argument("--intro-text", default=(
        "《How To Write A Song Without You》\n"
        "出自 2026 年电影《Power Ballad》，由 Nick Jonas 演唱。"
        "歌里把「写歌」与「失去一个人」绑在一起：若没有你，连旋律都无处落笔。"))
    a = ap.parse_args()
    make_intro(a.video_w, a.intro_text, f"{a.outdir}/intro_v.png")
    make_title(a.video_w,
               ["How To Write A Song", "Without You"],
               "Nick Jonas  ·  Power Ballad (2026)",
               f"{a.outdir}/title_v.png")


if __name__ == "__main__":
    main()
