# -*- coding: utf-8 -*-
"""
seal_maker.py — 篆体印章生成器（本地字体版，零网络）

数据来源：D:/DiskD/GitHub/Zhuantizi 的崇羲篆体字体 + 字典
形制：朱文红印（朱红字 + 朱红双线方边框 + 米白底），竖排右起
  默认 2 列；不足列时该列在上半部分（与竖排右起一致）

用法：
  python seal_maker.py --text "知常公子印" --output seal.png
  python seal_maker.py --text "龙火儿" --output seal.png --cols 2 --cell 260 --border 40
"""
import sys
import os
import math
import argparse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from PIL import Image, ImageDraw, ImageFont
import seal_core

SEAL_RED = (198, 30, 30, 255)
PAPER = (250, 249, 245)


def _placeholder(ch, cell, color):
    """暂无篆形时的本地楷体占位（同色，明确区别于真篆体但保持印面完整）。"""
    img = Image.new("RGBA", (cell, cell), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    try:
        f = ImageFont.truetype("C:/Windows/Fonts/simkai.ttf", int(cell * 0.7))
    except Exception:
        f = ImageFont.load_default()
    d.text((cell // 2, cell // 2), ch, font=f, fill=color, anchor="mm")
    return img


def main():
    ap = argparse.ArgumentParser(description="篆体印章生成器（本地字体）")
    ap.add_argument("--text", required=True, help="要刻的文字")
    ap.add_argument("--output", required=True, help="输出 PNG 路径")
    ap.add_argument("--cols", type=int, default=2, help="列数 C（默认2）")
    ap.add_argument("--cell", type=int, default=260, help="单字像素")
    ap.add_argument("--gap", type=int, default=14, help="字格间距")
    ap.add_argument("--border", type=int, default=40, help="边框留白")
    ap.add_argument("--white", action="store_true", help="白文（红底白字）")
    args = ap.parse_args()

    seal_core.check_env()
    seal_core.load_seal_dict()

    chars = [c for c in args.text if not c.isspace()]
    N = len(chars)
    if N == 0:
        print("错误：文字为空")
        return

    cols = max(1, args.cols)
    rows = math.ceil(N / cols)
    cell, gap, border = args.cell, args.gap, args.border

    inner_w = cols * cell + (cols + 1) * gap
    inner_h = rows * cell + (rows + 1) * gap
    S = max(inner_w, inner_h) + 2 * border
    ox0 = (S - inner_w) // 2
    oy0 = (S - inner_h) // 2

    if args.white:
        bg = SEAL_RED[:3]
        fg = (255, 255, 255, 255)
    else:
        bg = PAPER
        fg = SEAL_RED

    img = Image.new("RGB", (S, S), bg)
    d = ImageDraw.Draw(img)
    # 朱红双线方边框：外粗 + 内细
    d.rectangle([border, border, S - border - 1, S - border - 1], outline=SEAL_RED, width=6)
    d.rectangle([border + 8, border + 8, S - border - 9, S - border - 9], outline=SEAL_RED, width=2)

    missing = []
    for i, ch in enumerate(chars):
        col = cols - 1 - (i // rows)
        row = i % rows
        px0 = ox0 + gap + col * (cell + gap)
        py0 = oy0 + gap + row * (cell + gap)
        seal_img, trad, status = seal_core.render_char(ch, cell, fg)
        if seal_img is not None:
            img.paste(seal_img, (px0, py0), seal_img)
        else:
            ph = _placeholder(ch, cell, fg)
            img.paste(ph, (px0, py0), ph)
            missing.append(ch)

    img.save(args.output)
    mode = "白文(红底白字)" if args.white else "朱文(红字)"
    print(f"render done: 字数={N} 列C={cols} 行R={rows} 竖排右起 {mode} / 已生成：{args.output}")
    if missing:
        print(f"  暂无篆形(楷体占位)：{''.join(missing)}")


if __name__ == "__main__":
    main()
