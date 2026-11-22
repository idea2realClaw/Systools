"""Visual layer: background, speaker chips, 'now speaking' glow, and the
ffmpeg composition that turns one audio file + subtitles into a 720x1000
vertical video podcast.

Layout (720x1000):
  0-155   : two speaker chips (Emma left / David right), dim by default
  350-590 : animated audio waveform (white line + soft glow)
  760-960 : subtitles (handled by libass, bottom zone)
  996     : thin progress bar
A glow PNG is overlaid on a speaker's chip only while that speaker is talking
(enable=gated by their segment list) — the proven "who is talking" cue.
"""
import os
import shutil
import numpy as np
from PIL import Image, ImageDraw, ImageFont

EMMA_RGB = (255, 107, 157)    # #FF6B9D
DAVID_RGB = (77, 168, 255)    # #4DA8FF
WAVE_RGB = (234, 242, 255)    # #EAF2FF soft white


def _chip_layout(width, height):
    cw, ch, r = 260, 76, 38
    cy = int(height * 0.095)
    ex = int(width * 0.30)
    dx = int(width * 0.70)
    return {
        "cw": cw, "ch": ch, "r": r, "cy": cy,
        "emma": (ex, cy), "david": (dx, cy),
        "circle_r": 26, "circle_dx": 50,
    }


def _load_font(font_rel, size):
    p = font_rel
    if os.path.exists(p):
        try:
            return ImageFont.truetype(p, size)
        except Exception:
            pass
    try:
        return ImageFont.truetype("simhei.ttf", size)
    except Exception:
        return ImageFont.load_default()


def make_background(workdir, width=720, height=1000, font_rel="simhei.ttf",
                   emma_name="Emma", david_name="David", bg_top="#0B1026",
                   bg_bottom="#04060D"):
    lay = _chip_layout(width, height)
    img = Image.new("RGB", (width, height))
    px = img.load()
    top = np.array([int(bg_top[i:i + 2], 16) for i in (1, 3, 5)], float)
    bot = np.array([int(bg_bottom[i:i + 2], 16) for i in (1, 3, 5)], float)
    for y in range(height):
        t = y / height
        c = (top * (1 - t) + bot * t).astype(int)
        for x in range(width):
            px[x, y] = (int(c[0]), int(c[1]), int(c[2]))
    # faint radial glow behind the waveform zone
    cy_wave = int(height * 0.47)
    Y, X = np.mgrid[0:height, 0:width]
    d = np.sqrt((X - width / 2) ** 2 + (Y - cy_wave) ** 2)
    aura = np.clip(1 - d / (height * 0.55), 0, 1) ** 2 * 26
    arr = np.array(img).astype(float)
    for k, col in enumerate((60, 90, 160)):
        arr[:, :, k] += aura * (col / 160.0)
    img = Image.fromarray(np.clip(arr, 0, 255).astype("uint8"))

    d = ImageDraw.Draw(img, "RGBA")
    for (name, rgb, center) in ((emma_name, EMMA_RGB, lay["emma"]),
                                (david_name, DAVID_RGB, lay["david"])):
        cx, cy = center
        x0, y0 = cx - lay["cw"] // 2, cy - lay["ch"] // 2
        x1, y1 = cx + lay["cw"] // 2, cy + lay["ch"] // 2
        d.rounded_rectangle([x0, y0, x1, y1], radius=lay["r"],
                            fill=(20, 24, 40, 235), outline=(rgb[0], rgb[1], rgb[2], 90), width=2)
        ccx = x0 + lay["circle_dx"]
        d.ellipse([ccx - lay["circle_r"], cy - lay["circle_r"],
                   ccx + lay["circle_r"], cy + lay["circle_r"]],
                  fill=(rgb[0], rgb[1], rgb[2], 130))  # dim until speaking
        f = _load_font(font_rel, 34)
        tw = d.textlength(name, font=f)
        tx = ccx + lay["circle_r"] + 16
        d.text((tx, cy - 22), name, font=f, fill=(235, 238, 245, 255))
    out = os.path.join(workdir, "bg.png")
    img.save(out)
    return out


def make_glow(workdir, width=720, height=1000, color=EMMA_RGB,
              center=(216, 95), radius=120, peak=150, name="glow.png"):
    img = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    arr = np.zeros((height, width, 4), np.float32)
    Y, X = np.mgrid[0:height, 0:width]
    d = np.sqrt((X - center[0]) ** 2 + (Y - center[1]) ** 2)
    a = np.clip(1 - d / radius, 0, 1) ** 2 * peak
    arr[:, :, 0] = color[0]
    arr[:, :, 1] = color[1]
    arr[:, :, 2] = color[2]
    arr[:, :, 3] = a
    img = Image.fromarray(arr.astype("uint8"), "RGBA")
    out = os.path.join(workdir, name)
    img.save(out)
    return out


def _enable_expr(segments, is_female):
    """Build an ffmpeg enable expression that is true during a speaker's turns."""
    parts = []
    for (s, e, _t, _sp, fem) in segments:
        if fem == is_female:
            parts.append(f"between(t,{s:.3f},{e:.3f})")
    if not parts:
        return "0"
    return "gt(" + "+".join(parts) + ",0)"


def compose(ff, audio_path, workdir, segs, width=720, height=1000, fps=30,
             font_rel="simhei.ttf", out_path=None, emma_name="Emma",
             david_name="David", loudness=True):
    """Compose the final video podcast.

    segs: list of (start,end,text,speaker,is_female) — used only to gate the
    speaker glow (timing). Returns the output mp4 path.
    """
    from utils import get_duration, write_filter_file, ensure_font

    out_path = out_path or os.path.join(workdir, "podcast.mp4")
    dur = get_duration(ff, audio_path) or 0.0
    if dur <= 0:
        # fallback: estimate from last subtitle
        dur = max((s[1] for s in segs), default=10.0) + 1.0

    bg = make_background(workdir, width, height, font_rel, emma_name, david_name)
    glow_emma = make_glow(workdir, width, height, EMMA_RGB,
                          _chip_layout(width, height)["emma"], name="glow_emma.png")
    glow_david = make_glow(workdir, width, height, DAVID_RGB,
                           _chip_layout(width, height)["david"], name="glow_david.png")

    # ensure fonts available locally for libass (fontsdir=<workdir>/fonts, not '.',
    # so libass does not try to load every intermediate file as a font)
    font_base = ensure_font(workdir, os.path.splitext(font_rel)[0])
    fonts_dir = os.path.join(workdir, "fonts")
    os.makedirs(fonts_dir, exist_ok=True)
    src_font = os.path.join(workdir, font_base)
    if os.path.exists(src_font):
        shutil.copy(src_font, os.path.join(fonts_dir, font_base))

    wave_h = 240
    y_wave = int((height - wave_h) / 2) - 30
    sub_file = os.path.join(workdir, "subs.ass")
    sub_name = os.path.basename(sub_file)

    # Build the single-line filtergraph.
    # NOTE: ffmpeg 8.1.1 does not allow a link to fan out to two filters
    # implicitly; use split=2 to duplicate the waveform stream.
    wc = f"0x{WAVE_RGB[0]:02X}{WAVE_RGB[1]:02X}{WAVE_RGB[2]:02X}"
    g = []
    # showwaves draws ONE centred line per SAMPLE. At the source rate (commonly
    # 16 kHz) a 30 fps frame only carries ~530 samples for 720 columns, so ~25%
    # of columns stay empty and the "waveform" degenerates into a comb of
    # diamonds. Upsampling to 48 kHz yields ~1600 samples/frame and fills the
    # band while keeping the animation smooth.
    # `draw=full` paints each sample at full opacity. The default `draw=scale`
    # anti-aliases by coverage, and because showwaves' RGBA buffer is
    # PREMULTIPLIED (stored RGB = colour x coverage) and ffmpeg's overlay treats
    # it as straight alpha, the waveform renders as muddy grey (~80,83,88)
    # instead of the intended near-white. `draw=full` avoids that entirely, so
    # no colorkey/alpha repair is needed.
    g.append(
        f"[0:a]aformat=channel_layouts=mono,aresample=48000,"
        f"showwaves=s={width}x{wave_h}:mode=cline:draw=full:rate={fps}:"
        f"colors={wc},format=rgba[wv]")
    g.append("[wv]split=2[wvSharp][wvGlow]")
    g.append("[wvGlow]gblur=sigma=10[glowwave]")
    g.append(f"[1:v]scale={width}:{height}:flags=lanczos,setsar=1[bg]")
    g.append(f"[bg][glowwave]overlay=x=0:y={y_wave}[b1]")
    g.append(f"[b1][wvSharp]overlay=x=0:y={y_wave}[b2]")
    g.append(f"[b2]subtitles={sub_name}:fontsdir=fonts[vsub]")
    en_emma = _enable_expr(segs, True)
    en_david = _enable_expr(segs, False)
    g.append(f"[vsub][2:v]overlay=0:0:enable='{en_emma}'[v1]")
    g.append(f"[v1][3:v]overlay=0:0:enable='{en_david}'[v2]")
    g.append(f"[v2]drawbox=x=0:y={height-4}:w='iw*t/{dur:.3f}':h=4:"
             f"color={wc}:t=fill[outv]")
    if loudness:
        g.append(f"[0:a]loudnorm=I=-16:TP=-1.5:LRA=11[aout]")
    else:
        g.append("[0:a]anull[aout]")

    fg = ";".join(g)
    fg_file = write_filter_file(os.path.join(workdir, "filter.txt"), fg)

    cmd = [
        ff, "-y",
        "-i", audio_path,
        "-i", bg,
        "-i", glow_emma,
        "-i", glow_david,
        "-/filter_complex", fg_file,
        "-map", "[outv]", "-map", "[aout]",
        "-c:v", "libx264", "-crf", "20", "-preset", "medium",
        "-pix_fmt", "yuv420p", "-r", str(fps),
        "-c:a", "aac", "-b:a", "192k",
        "-movflags", "+faststart",
        out_path,
    ]
    return cmd, out_path, dur
