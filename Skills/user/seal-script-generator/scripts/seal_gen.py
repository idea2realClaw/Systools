# -*- coding: utf-8 -*-
"""
seal_gen.py — 篆体字长卷生成器（本地字体版，零网络）

数据来源：D:/DiskD/GitHub/Zhuantizi 的崇羲篆体字体 + 字典
排版：竖排右起（先填满最右列，自上而下；再向左列）

用法：
  python seal_gen.py --text "要生成的文字" --output out.png
  python seal_gen.py --text "龙火儿" --output out.png --rows 2 --cols 2 --cell 200 --no-grid
"""
import sys
import os
import math
import argparse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from PIL import Image, ImageDraw, ImageFont
import seal_core


def _placeholder(ch, cell, color):
    """暂无篆形时的本地楷体占位（灰色，明确区别于真篆体）。"""
    img = Image.new("RGBA", (cell, cell), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    try:
        f = ImageFont.truetype("C:/Windows/Fonts/simkai.ttf", int(cell * 0.7))
    except Exception:
        f = ImageFont.load_default()
    d.text((cell // 2, cell // 2), ch, font=f, fill=(150, 150, 150, 255), anchor="mm")
    return img


def main():
    ap = argparse.ArgumentParser(description="篆体字长卷生成器（本地字体）")
    ap.add_argument("--text", required=True, help="要生成的文字")
    ap.add_argument("--output", required=True, help="输出 PNG 路径")
    ap.add_argument("--rows", type=int, default=0, help="行数 R（不填自动算）")
    ap.add_argument("--cols", type=int, default=0, help="列数 C（不填自动算）")
    ap.add_argument("--cell", type=int, default=200, help="单字像素")
    ap.add_argument("--gap", type=int, default=16, help="字格间距")
    ap.add_argument("--no-grid", action="store_true", help="不画格线")
    ap.add_argument("--color", default="0,0,0", help="字色 R,G,B（默认黑）")
    args = ap.parse_args()

    seal_core.check_env()
    seal_core.load_seal_dict()

    parts = [int(x) for x in args.color.split(",")]
    if len(parts) == 3:
        color = tuple(parts) + (255,)
    else:
        color = (0, 0, 0, 255)

    chars = [c for c in args.text if not c.isspace()]
    N = len(chars)
    if N == 0:
        print("错误：文字为空")
        return

    if args.rows > 0 and args.cols > 0:
        rows, cols = args.rows, args.cols
    elif args.rows > 0:
        rows, cols = args.rows, math.ceil(N / args.rows)
    elif args.cols > 0:
        rows, cols = math.ceil(N / args.cols), args.cols
    else:
        rows = math.ceil(math.sqrt(N))
        cols = math.ceil(N / rows)

    cell, gap = args.cell, args.gap
    inner_w = cols * cell + (cols + 1) * gap
    inner_h = rows * cell + (rows + 1) * gap
    img = Image.new("RGB", (inner_w, inner_h), (255, 255, 255))

    if not args.no_grid:
        d = ImageDraw.Draw(img)
        for c in range(cols + 1):
            x = gap + c * (cell + gap) - gap // 2
            d.line([(x, 0), (x, inner_h)], fill=(235, 235, 235), width=1)
        for r in range(rows + 1):
            y = gap + r * (cell + gap) - gap // 2
            d.line([(0, y), (inner_w, y)], fill=(235, 235, 235), width=1)

    missing = []
    fallback = []
    for i, ch in enumerate(chars):
        # 竖排右起
        col = cols - 1 - (i // rows)
        row = i % rows
        x0 = gap + col * (cell + gap)
        y0 = gap + row * (cell + gap)
        seal_img, trad, status = seal_core.render_char(ch, cell, color)
        if seal_img is not None:
            img.paste(seal_img, (x0, y0), seal_img)
            if status == "fallback_seal":
                fallback.append(ch)
        else:
            ph = _placeholder(ch, cell, color)
            img.paste(ph, (x0, y0), ph)
            missing.append(ch)

    img.save(args.output)
    print(f"render done: 字数={N} 列C={cols} 行R={rows} 竖排右起 / 已生成：{args.output}")
    if fallback:
        print(f"  主字体无、已用霞鹜备用字体：{''.join(fallback)}")
    if missing:
        print(f"  暂无篆形(楷体占位)：{''.join(missing)}")


if __name__ == "__main__":
    main()
