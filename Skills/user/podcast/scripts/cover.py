#!/usr/bin/env python3
"""生成高级感竖/方播客封面（带清晰中文标题）。

只用 Pillow，不调用任何文生图模型 —— 这样中文标题是矢量字体渲染，
绝不会像 AI 生图那样糊成乱码。设计语言与视频播客一致（深蓝黑底 + 珊瑚/金色光晕
+ 太极 watermark + 七习惯点阵），可复用 design.md 的配色。

用法
----
    python scripts/cover.py --title "高效能人士的七个习惯" \
        --subtitle "× 阴阳五行" --out cover.png --width 720 --height 720

参数
----
--title        主标题（必填，支持自动折行）
--subtitle     副标题（可选，用 accent2 金色）
--kicker       顶部小标签，默认 "播客 PODCAST"
--out          输出路径，默认 cover.png
--width/--height  默认 720x720（正方形，适配短视频封面）
--accent1      说话人珊瑚色，默认 #FF6B9D
--accent2      点缀金色，默认 #FFC85A
"""
import argparse
import os

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

FONT_DIRS = [
    r"C:/Windows/Fonts",
    "/usr/share/fonts",
    "/System/Library/Fonts",
    "/Library/Fonts",
]


def find_font(name):
    if os.path.exists(name):
        return name
    for d in FONT_DIRS:
        p = os.path.join(d, name)
        if os.path.exists(p):
            return p
    return None


def load_font(size, prefer_bold=True):
    """优先用黑体/思源黑体等中文粗体，找不到再退回默认字体。"""
    names = (
        ["simhei.ttf", "NotoSansSC-Regular.ttf", "msyhbd.ttc",
         "STZHONGS.TTF", "SIMLI.TTF", "simsun.ttc"]
        if prefer_bold else
        ["NotoSansSC-Regular.ttf", "simhei.ttf", "msyh.ttc", "simsun.ttc"]
    )
    for n in names:
        p = find_font(n)
        if p:
            try:
                return ImageFont.truetype(p, size)
            except Exception:
                continue
    return ImageFont.load_default()


def vgradient(w, h, top, bottom):
    top = np.array(top, dtype=float)
    bottom = np.array(bottom, dtype=float)
    # t: (h,1,1) -> grad: (h,1,3) -> broadcast to (h,w,3)
    t = np.linspace(0, 1, h)[:, None, None]
    grad = top[None, None, :] * (1 - t) + bottom[None, None, :] * t
    arr = np.broadcast_to(grad, (h, w, 3)).astype(np.uint8)
    return arr


def radial_glow(size, center, radius, color, max_alpha=1.0):
    w, h = size
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    cx, cy = center
    steps = 64
    for i in range(steps, 0, -1):
        r = radius * i / steps
        a = int(255 * max_alpha * (1 - i / steps) ** 2)
        d.ellipse([cx - r, cy - r, cx + r, cy + r],
                  fill=(color[0], color[1], color[2], a))
    return img


def draw_taiji(draw, cx, cy, r, a=0.20,
               light=(235, 240, 255), dark=(40, 52, 86)):
    """半透明太极（阴阳）图，作为高级感 watermark。"""
    lv = (*light, int(255 * a))
    dv = (*dark, int(255 * a))
    # 两半
    draw.pieslice([cx - r, cy - r, cx + r, cy + r], 90, 270, fill=lv)
    draw.pieslice([cx - r, cy - r, cx + r, cy + r], 270, 90, fill=dv)
    rr = r / 2.0
    # 上下两个小圆（S 形分界）
    draw.ellipse([cx - rr, cy - rr, cx + rr, cy], fill=lv)
    draw.ellipse([cx - rr, cy, cx + rr, cy + rr], fill=dv)
    # 鱼眼
    dot = rr * 0.32
    draw.ellipse([cx - dot, cy - rr - dot, cx + dot, cy - rr + dot], fill=dv)
    draw.ellipse([cx - dot, cy + rr - dot, cx + dot, cy + rr + dot], fill=lv)


def draw_seven_dots(draw, cx, cy, r, color, alpha=70):
    """七习惯点阵：环绕太极的 7 个圆点。"""
    for k in range(7):
        ang = -90 + k * (360 / 7)
        rad = np.deg2rad(ang)
        x = cx + r * np.cos(rad)
        y = cy + r * np.sin(rad)
        d = r * 0.10
        draw.ellipse([x - d, y - d, x + d, y + d],
                     fill=(color[0], color[1], color[2], alpha))


def draw_glow_text(img, text, font, xy, fill, glow, sigma=8, glow_alpha=130):
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ImageDraw.Draw(layer).text(xy, text, font=font, fill=(*glow, glow_alpha))
    layer = layer.filter(ImageFilter.GaussianBlur(sigma))
    img.alpha_composite(layer)
    ImageDraw.Draw(img).text(xy, text, font=font, fill=fill)


def draw_mic(draw, cx, top_y, color, scale=1.0):
    """在 (cx, top_y) 处绘制一个简洁的麦克风图标（播客常用）。"""
    hw = int(46 * scale)          # 麦头宽
    hh = int(64 * scale)          # 麦头高
    # 麦头（竖向胶囊）
    draw.rounded_rectangle(
        [cx - hw // 2, top_y, cx + hw // 2, top_y + hh],
        radius=hw // 2, fill=(*color, 255))
    # 网罩横线（略深）
    g = tuple(max(0, c - 45) for c in color[:3]) + (130,)
    for i in range(1, 5):
        yy = top_y + hh * i / 5
        draw.line([cx - hw // 2 + 6, yy, cx + hw // 2 - 6, yy],
                  fill=g, width=2)
    # 麦杆
    stem_top = top_y + hh
    stem_bottom = stem_top + int(16 * scale)
    draw.line([cx, stem_top, cx, stem_bottom], fill=(*color, 255), width=5)
    # U 形底座
    R = int(22 * scale)
    draw.arc([cx - R, stem_bottom - R, cx + R, stem_bottom + R],
             start=20, end=160, fill=(*color, 255), width=5)


def wrap_cjk(text, font, draw, max_w):
    """贪心中文字符折行（遇标点也可断）。"""
    lines, cur = [], ""
    for ch in text:
        test = cur + ch
        if draw.textlength(test, font=font) > max_w and cur:
            lines.append(cur)
            cur = ch
        else:
            cur = test
    if cur:
        lines.append(cur)
    return lines


def make_cover(title, subtitle="", kicker="播客 PODCAST", out="cover.png",
               width=720, height=720, accent1=(255, 107, 157),
               accent2=(255, 200, 90), mic=False,
               bg_top=(11, 16, 38), bg_bottom=(4, 6, 13)):
    w, h = width, height
    arr = vgradient(w, h, bg_top, bg_bottom)
    img = Image.fromarray(arr, "RGB").convert("RGBA")

    # 背景光晕
    g1 = radial_glow((w, h), (int(w * 0.34), int(h * 0.28)),
                     int(w * 0.45), accent2, 0.10)
    g2 = radial_glow((w, h), (int(w * 0.74), int(h * 0.70)),
                     int(w * 0.42), accent1, 0.12)
    img = Image.alpha_composite(img, g1)
    img = Image.alpha_composite(img, g2)

    draw = ImageDraw.Draw(img, "RGBA")

    # 太极 watermark + 七习惯点阵（中上）
    tc = (int(w * 0.5), int(h * 0.30))
    tr = int(w * 0.085)
    draw_seven_dots(draw, tc[0], tc[1], tr * 1.5, accent1, alpha=60)
    draw_taiji(draw, tc[0], tc[1], tr, a=0.22)

    # 顶部 kicker（空字符串则跳过）
    if kicker:
        kf = load_font(int(h * 0.028), prefer_bold=False)
        kw = draw.textlength(kicker, font=kf)
        draw.text(((w - kw) / 2, h * 0.135), kicker, font=kf,
                  fill=(185, 195, 225, 210))

    # 主标题（自动折行 + 发光）
    tf = load_font(int(h * 0.082))
    max_w = w * 0.86
    lines = wrap_cjk(title, tf, draw, max_w)
    lh = tf.size * 1.14
    total_h = lh * len(lines)
    y = h * 0.50 - total_h / 2
    for ln in lines:
        lw = draw.textlength(ln, font=tf)
        x = (w - lw) / 2
        draw_glow_text(img, ln, tf, (x, y), (255, 255, 255, 245),
                       accent2, sigma=10, glow_alpha=110)
        y += lh
    draw = ImageDraw.Draw(img, "RGBA")  # 重新拿 draw（原被 glow 覆盖）

    # 分隔线
    dy = y + h * 0.02
    draw.line([(w * 0.32, dy), (w * 0.68, dy)],
              fill=(accent1[0], accent1[1], accent1[2], 170), width=2)

    # 副标题（金色）
    if subtitle:
        sf = load_font(int(h * 0.050))
        sw = draw.textlength(subtitle, font=sf)
        draw_glow_text(img, subtitle, sf, ((w - sw) / 2, dy + h * 0.035),
                       (*accent2, 235), accent2, sigma=6, glow_alpha=120)
        if mic:
            # 副标题正下方居中绘制麦克风图标
            draw = ImageDraw.Draw(img, "RGBA")
            mic_top = dy + h * 0.035 + int(h * 0.050) + h * 0.045
            draw_mic(draw, w / 2, mic_top, accent1, scale=h / 720.0)

    img.convert("RGB").save(out)
    print(f"[cover] 已生成 {out} ({w}x{h})")


def main():
    ap = argparse.ArgumentParser(description="生成带文字标题的播客封面")
    ap.add_argument("--title", required=True, help="主标题（支持自动折行）")
    ap.add_argument("--subtitle", default="", help="副标题（金色点缀）")
    ap.add_argument("--kicker", default="播客 PODCAST", help="顶部小标签（传空字符串可去掉）")
    ap.add_argument("--mic", action="store_true", help="在副标题下方加麦克风图标")
    ap.add_argument("--out", default="cover.png", help="输出路径")
    ap.add_argument("--width", type=int, default=720)
    ap.add_argument("--height", type=int, default=720)
    ap.add_argument("--accent1", default="#FF6B9D", help="说话人珊瑚色")
    ap.add_argument("--accent2", default="#FFC85A", help="点缀金色")
    args = ap.parse_args()

    def hex2rgb(hx):
        hx = hx.lstrip("#")
        return tuple(int(hx[i:i + 2], 16) for i in (0, 2, 4))

    make_cover(
        title=args.title, subtitle=args.subtitle, kicker=args.kicker,
        out=args.out, width=args.width, height=args.height,
        accent1=hex2rgb(args.accent1), accent2=hex2rgb(args.accent2),
        mic=args.mic,
    )


if __name__ == "__main__":
    main()
