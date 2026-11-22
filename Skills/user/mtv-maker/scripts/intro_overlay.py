#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
intro_overlay.py — 在成品 MTV 的开头叠加「歌手/歌曲简介」滚动字幕，并可接一段「歌名卡」。

模式（--mode）：
- band（默认）：简介以半透明暗色面板形式出现在画面底部，文字在面板内滚动。
- fullscreen：整屏半透明暗色底 + 文字在整屏内垂直滚动。

滚动起点（--scroll-from，仅 fullscreen 生效）：
- center（默认）：文字从屏幕中央开始，向上滚出顶部。
- bottom：文字从屏幕最下方开始，向上滚动（首帧即贴底可见）。

歌名卡（--title-text + --title-duration）：
- 在简介滚动结束后，整屏暗底 + 居中「歌名卡」（标题 + 副标题），静止停留 N 秒。

约束：
- 文字被严格限制在视频画面内，绝不溢出边界。
- 默认中文用 Songti SC（同时含拉丁字形，英文歌名也适用）。

用法：
  python3 intro_overlay.py --video in.mp4 --text-file intro.txt --out out.mp4 --mode fullscreen --scroll-from bottom --title-text "Woman in Love\n达娜·温纳 · Dana Winner" --title-duration 5
"""
import argparse
import os
import re
import subprocess
import sys
import tempfile

from PIL import Image, ImageDraw, ImageFont

FF = "/Users/zhuxiaodong/.workbuddy/binaries/python/envs/default/lib/python3.13/site-packages/imageio_ffmpeg/binaries/ffmpeg-macos-aarch64-v7.1"

KNOWN_FONTS = {
    "Songti SC": "/System/Library/Fonts/Supplemental/Songti.ttc",
    "Songti": "/System/Library/Fonts/Supplemental/Songti.ttc",
    "STSong": "/System/Library/Fonts/Supplemental/Songti.ttc",
    "Snell Roundhand": "/System/Library/Fonts/Supplemental/SnellRoundhand.ttc",
}


def get_ffmpeg():
    if os.path.exists(FF):
        return FF
    for p in ["/opt/homebrew/bin/ffmpeg", "ffmpeg"]:
        try:
            subprocess.run([p, "-version"], capture_output=True, check=True)
            return p
        except Exception:
            pass
    raise RuntimeError("ffmpeg 不可用（imageio-ffmpeg 静态二进制缺失）")


def run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        sys.stderr.write(r.stderr)
        raise RuntimeError("ffmpeg 失败: " + " ".join(cmd[:8]))
    return r


def resolve_font(name):
    try:
        out = subprocess.run(
            ["fc-match", "-f", "%{file}", name],
            capture_output=True, text=True,
        ).stdout.strip()
        if out and os.path.exists(out) and "Verdana" not in out:
            return out
    except Exception:
        pass
    if name in KNOWN_FONTS and os.path.exists(KNOWN_FONTS[name]):
        return KNOWN_FONTS[name]
    return KNOWN_FONTS["Songti SC"]


def probe(video):
    r = subprocess.run(
        [get_ffmpeg(), "-i", video],
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
    )
    s = r.stdout
    W = H = 0
    dur = 0.0
    has_audio = False
    for line in s.splitlines():
        if "Stream #" in line and "Video:" in line:
            m = re.search(r"(\d{2,5})x(\d{2,5})", line)
            if m:
                W, H = int(m.group(1)), int(m.group(2))
        if "Stream #" in line and "Audio:" in line:
            has_audio = True
        if line.strip().startswith("Duration:"):
            m = re.search(r"Duration:\s*(\d+):(\d+):(\d+\.\d+)", line)
            if m:
                dur = int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3))
    if W == 0 or H == 0:
        raise RuntimeError("无法解析视频分辨率: " + video)
    return W, H, dur, has_audio


def wrap_text(text, font, max_w):
    """按像素宽度逐字折行（中文友好）。返回行列表。"""
    lines = []
    for para in text.split("\n"):
        if para == "":
            lines.append("")
            continue
        cur = ""
        for ch in para:
            if font.getlength(cur + ch) <= max_w:
                cur += ch
            else:
                if cur:
                    lines.append(cur)
                cur = ch
        lines.append(cur)
    return lines


def make_text_png(text, font_path, font_size, max_w, side_margin=48, v_padding=28, line_spacing=12):
    font = ImageFont.truetype(font_path, font_size)
    lines = wrap_text(text, font, max_w)
    line_h = font_size + line_spacing
    block_w = max((font.getlength(ln) for ln in lines), default=0)
    canvas_w = int(min(block_w + 2 * side_margin, max_w + 2 * side_margin))
    TH = int(len(lines) * line_h + 2 * v_padding)
    img = Image.new("RGBA", (canvas_w, TH), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    y = v_padding
    for ln in lines:
        d.text((side_margin, y), ln, font=font,
               fill=(255, 255, 255, 255),
               stroke_width=2, stroke_fill=(0, 0, 0, 210))
        y += line_h
    return img, TH, canvas_w


def make_title_card_png(title_text, font_path, title_size=66, sub_size=34,
                        pad=64, panel_fill=(0, 0, 0, 150), panel_outline=(255, 255, 255, 200)):
    """生成居中「歌名卡」PNG：半透明圆角暗面板 + 白色描边标题/副标题。"""
    lines = [ln for ln in title_text.split("\n") if ln.strip() != ""]
    if not lines:
        raise RuntimeError("歌名卡文字为空")
    f_title = ImageFont.truetype(font_path, title_size)
    f_sub = ImageFont.truetype(font_path, sub_size)
    title = lines[0]
    subs = lines[1:]
    tw = f_title.getlength(title)
    sub_tws = [f_sub.getlength(s) for s in subs]
    max_w = max([tw] + sub_tws)
    lh_title = title_size + 18
    lh_sub = sub_size + 12
    total_h = int(pad * 2 + lh_title + len(subs) * lh_sub)
    total_w = int(max_w + pad * 2)
    img = Image.new("RGBA", (total_w, total_h), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([4, 4, total_w - 4, total_h - 4], radius=30,
                        fill=panel_fill, outline=panel_outline, width=3)
    y = pad
    d.text(((total_w - tw) / 2, y), title, font=f_title,
           fill=(255, 255, 255, 255), stroke_width=3, stroke_fill=(0, 0, 0, 230))
    y += lh_title
    for s, stw in zip(subs, sub_tws):
        d.text(((total_w - stw) / 2, y), s, font=f_sub,
               fill=(255, 255, 255, 255), stroke_width=2, stroke_fill=(0, 0, 0, 220))
        y += lh_sub
    return img, total_h, total_w


def make_fg_clip(ffp, text_png, canvas_w, TH, duration, y_expr, dim_alpha, fade, W, H, tmp, name):
    """生成一段前景片段（暗底 + 文字），时长 duration，用于叠加到视频。"""
    clip = os.path.join(tmp, name)
    fd = min(fade, duration / 2.0)
    fc = (
        f"color=c=black@0.0:s={W}x{H}:r=25:d={duration},format=rgba,"
        f"drawbox=x=0:y=0:w={W}:h={H}:color=black@{dim_alpha:.2f}:t=fill[bg];"
        f"[0:v]format=rgba[tx];"
        f"[bg][tx]overlay=x=(W-{canvas_w})/2:y='{y_expr}'[v0]"
    )
    if fd > 0:
        fc += f";[v0]fade=in:0:d={fd}:alpha=1,fade=out:st={duration-fd:.2f}:d={fd}:alpha=1[v]"
    else:
        fc += ";[v0]copy[v]"
    run([
        ffp, "-loop", "1", "-i", text_png,
        "-filter_complex", fc, "-map", "[v]", "-t", str(duration), "-c:v", "qtrle", clip,
    ])
    return clip


def add_intro_overlay(video_in, out_path, intro_text,
                      duration=5.0, font="Songti SC", font_size=32,
                      mode="band", band_ratio=0.30, dim_alpha=0.5, fade=0.6,
                      scroll_from="center", title_text=None, title_duration=5.0):
    W, H, dur, has_audio = probe(video_in)
    if duration >= dur - 0.3:
        duration = max(1.0, dur - 0.3)
        print(f"[warn] duration 超过视频长度，已裁剪为 {duration:.1f}s")
    D = round(duration, 2)
    T = round(title_duration, 2) if title_text else 0.0
    total_head = D + T

    fullscreen = (mode == "fullscreen")
    if fullscreen:
        bandH = H
        band_top = 0
        side_margin = max(40, int(W * 0.06))
        fade = 0.0  # 整屏模式首帧即需可见
    else:
        bandH = int(round(H * band_ratio))
        band_top = H - bandH
        side_margin = max(40, int(W * 0.05))

    max_w = W - 2 * side_margin
    ffp = get_ffmpeg()
    tmp = tempfile.mkdtemp(prefix="intro_")
    font_path = resolve_font(font)
    print(f"[info] 模式={mode} scroll={scroll_from} 字体={font_path} 分辨率 {W}x{H} 时长 {dur:.1f}s")

    # 1) 简介文字 PNG
    text_img, TH, canvas_w = make_text_png(intro_text, font_path, font_size, max_w, side_margin)
    text_png = os.path.join(tmp, "text.png")
    text_img.save(text_png)

    # 2) 简介 y 表达式
    if fullscreen:
        if scroll_from == "bottom":
            # 文字从屏幕最下方开始（底对齐），向上滚出顶部
            y_start = H - TH - 10
            y_end = -TH
        else:
            y_start = (H - TH) / 2.0
            y_end = -TH
        y_expr = f"{y_start:.2f} + ({y_end:.2f} - {y_start:.2f}) * t / {D}"
    else:
        if TH <= bandH:
            y_expr = f"( {bandH} - {TH} ) / 2"          # 静态居中
        else:
            y_expr = f"( {bandH} - {TH} ) * ( t / {D} )"  # 垂直滚动（向上）

    intro_clip = make_fg_clip(ffp, text_png, canvas_w, TH, D, y_expr, dim_alpha, fade, W, bandH, tmp, "band.mov")
    print(f"[info] 滚动简介片段已生成: {intro_clip}")

    # 3) 歌名卡片段（整屏暗底 + 居中静态，fullscreen 尺寸）
    clips = [(intro_clip, band_top, D)]
    if title_text:
        title_img, TTH, tcanvas_w = make_title_card_png(title_text, font_path)
        title_png = os.path.join(tmp, "title.png")
        title_img.save(title_png)
        title_y_expr = f"( {H} - {TTH} ) / 2"
        title_clip = make_fg_clip(ffp, title_png, tcanvas_w, TTH, T, title_y_expr, dim_alpha, 0.0, W, H, tmp, "title.mov")
        clips.append((title_clip, 0, T))
        print(f"[info] 歌名卡片段已生成: {title_clip}")

    # 4) 把各前景片段分别叠加到视频对应时间段，再与剩余部分拼接
    segs = []
    overlay_outs = []
    cur = 0.0
    for i, (clip, ov_y, d) in enumerate(clips):
        tin = f"[0:v]trim={cur:.2f}:{cur+d:.2f},setpts=PTS-STARTPTS[s{i}in]"
        ovl = f"[s{i}in][{i+1}:v]overlay=0:{ov_y}:shortest=1[s{i}o]"
        segs.append(tin)
        segs.append(ovl)
        overlay_outs.append(f"[s{i}o]")
        cur += d
    tail = f"[0:v]trim={total_head:.2f},setpts=PTS-STARTPTS[tv]"
    concat_ins = "".join(overlay_outs) + "[tv]"
    n = len(overlay_outs) + 1
    cat = f"{concat_ins}concat=n={n}:v=1:a=0[vout]"
    segs.append(tail)
    segs.append(cat)
    fc2 = ";".join(segs)
    input_clips = [video_in] + [c for c, _, _ in clips]
    cmd = [ffp, "-i", input_clips[0]]
    for c in input_clips[1:]:
        cmd += ["-i", c]
    cmd += ["-filter_complex", fc2, "-map", "[vout]",
            "-c:v", "libx264", "-crf", "20", "-preset", "medium",
            "-movflags", "+faststart", out_path]
    run(cmd)
    print(f"[ok] 已生成带简介/歌名卡的 MTV: {out_path}")
    return out_path


def main():
    ap = argparse.ArgumentParser(description="在 MTV 开头叠加滚动歌手/歌曲简介（可选接歌名卡）")
    ap.add_argument("--video", required=True, help="成品 MTV 路径")
    ap.add_argument("--text", help="简介文字（与 --text-file 二选一）")
    ap.add_argument("--text-file", help="简介文字文件（UTF-8）")
    ap.add_argument("--out", required=True, help="输出 MP4 路径")
    ap.add_argument("--duration", type=float, default=5.0, help="简介显示秒数（默认 5）")
    ap.add_argument("--font", default="Songti SC", help="字体名（中文用 Songti SC；手写体用 Snell Roundhand）")
    ap.add_argument("--font-size", type=int, default=32, help="字号（默认 32）")
    ap.add_argument("--mode", default="band", choices=["band", "fullscreen"],
                    help="band=底部面板滚动；fullscreen=整屏滚动（默认 band）")
    ap.add_argument("--band-ratio", type=float, default=0.30, help="band 模式下底部面板占画面高度比例（默认 0.30）")
    ap.add_argument("--dim", type=float, default=0.5, help="暗色底不透明度 0-1（默认 0.5）")
    ap.add_argument("--fade", type=float, default=0.6, help="淡入淡出秒数（band 默认 0.6；fullscreen 强制 0）")
    ap.add_argument("--scroll-from", default="center", choices=["center", "bottom"],
                    help="fullscreen 模式下文字起点：center=中央；bottom=最下方（默认 center）")
    ap.add_argument("--title-text", help="歌名卡文字，可用换行（首行标题，其余副标题）")
    ap.add_argument("--title-text-file", help="歌名卡文字文件（UTF-8，与 --title-text 二选一）")
    ap.add_argument("--title-duration", type=float, default=5.0, help="歌名卡静止停留秒数（默认 5）")
    args = ap.parse_args()

    if args.text_file:
        with open(args.text_file, "r", encoding="utf-8") as f:
            text = f.read().strip()
    elif args.text:
        text = args.text
    else:
        ap.error("必须提供 --text 或 --text-file")

    if args.title_text_file:
        with open(args.title_text_file, "r", encoding="utf-8") as f:
            title_text = f.read().strip()
    else:
        title_text = args.title_text

    add_intro_overlay(
        args.video, args.out, text,
        duration=args.duration, font=args.font, font_size=args.font_size,
        mode=args.mode, band_ratio=args.band_ratio, dim_alpha=args.dim, fade=args.fade,
        scroll_from=args.scroll_from, title_text=title_text, title_duration=args.title_duration,
    )


if __name__ == "__main__":
    main()
