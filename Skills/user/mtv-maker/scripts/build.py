"""视频合成：三段式健壮管线。
1) 把每个素材片段单独渲染成统一分辨率（默认跟随素材，亦可显式指定）的 CFR 标准片段
   （视频用 -ss/-t 截取，图片用 zoompan 做 Ken Burns）
2) 用 xfade 把所有片段交叉淡入淡出串成背景 bg.mp4
3) 在 bg 上叠加 drawtext 字幕链（半透明灰色挡板 + 手写体，字号随分辨率自适应）+ 音轨，输出最终 mp4
分辨率不限于 720p：默认自动取素材最大分辨率（受 --max-height 约束），也可 --width/--height 任意指定。
"""
import os
import re
import subprocess
import tempfile
from ffmpeg_util import get_ffmpeg, get_duration, run
from subtitles import (resolve_font, resolve_fontsize,
                       build_drawtext_chain, esc_drawtext)

IMG_EXT = (".png", ".jpg", ".jpeg", ".webp", ".bmp", ".gif")
VID_EXT = (".mp4", ".mov", ".mkv", ".webm", ".m4v", ".avi")


def _has_video_stream(ff, path):
    """确认文件确实含有视频流（过滤 DASH 纯音频流/碎片等无效文件）。

    注意：imageio-ffmpeg 只提供 ffmpeg 二进制，不带 ffprobe，
    因此用 `ffmpeg -i` 的 stderr 解析 'Video:' 关键字来判断。
    """
    try:
        r = subprocess.run([ff, "-hide_banner", "-i", path],
                           capture_output=True, text=True, timeout=60)
        return "Video:" in (r.stderr + r.stdout)
    except Exception:
        return False


def plan_segments(videos, images, target, vdur, video_chunk=25.0,
                  image_dur=10.0, xfade=0.8, max_segs=60):
    """交替排列视频片段与照片，覆盖 target 秒（多留一点余量，最后用 -shortest 裁到音频长度）。"""
    segs = []
    vpos = {v: 0.0 for v in videos}
    vi = ii = 0
    eff = 0.0
    while eff < target and len(segs) < max_segs:
        want_video = bool(videos) and (not images or len(segs) % 2 == 0)
        if want_video or not images:
            if not videos:
                break
            v = videos[vi % len(videos)]
            vi += 1
            d = video_chunk
            total = vdur.get(v, 0.0)
            if total > 0 and vpos[v] + d > total:
                d = max(2.0, total - vpos[v])
                if d <= 2.0:
                    vpos[v] = 0.0
                    d = video_chunk
                else:
                    start = vpos[v]
                    vpos[v] = 0.0
                    segs.append(("video", v, start, d))
                    eff = sum(s[3] for s in segs) - (len(segs) - 1) * xfade
                    continue
            start = vpos[v]
            vpos[v] += d
            segs.append(("video", v, start, d))
        else:
            img = images[ii % len(images)]
            ii += 1
            segs.append(("image", img, 0.0, image_dur))
        eff = sum(s[3] for s in segs) - (len(segs) - 1) * xfade
    return segs


def _write_fg(content, name):
    path = os.path.join(tempfile.gettempdir(), f"{name}_{os.getpid()}.txt")
    with open(path, "w", encoding="utf-8") as f:
        f.write(content)
    return path


def detect_resolution(ff, media_paths, max_height=0):
    """探测素材的最大分辨率，作为目标输出尺寸。

    - 扫描视频/图片，取其中最大的 (w, h)
    - 若 max_height>0 且探测高度超过它，则等比缩放到 max_height
    - 最终宽高对齐为偶数（h264/yuv420p 要求）
    - 探测不到时回退 1280x720
    """
    best = (0, 0)
    best_vid = (0, 0)
    for m in media_paths:
        try:
            s = subprocess.run([ff, "-hide_banner", "-i", m],
                               capture_output=True, text=True, timeout=60).stderr
            mt = re.search(r"Stream .*?Video:.*?(\d{2,5})x(\d{2,5})", s)
            if not mt:
                continue
            w, h = int(mt.group(1)), int(mt.group(2))
            if w * h > best[0] * best[1]:
                best = (w, h)
            # 视频文件（按扩展名）优先作为输出基准，避免被竖图撑成竖屏
            if m.lower().endswith(VID_EXT) and w * h > best_vid[0] * best_vid[1]:
                best_vid = (w, h)
        except Exception:
            pass
    w, h = best_vid if best_vid[0] > 0 else best
    if w <= 0 or h <= 0:
        return (1280, 720)
    if max_height and h > max_height:
        w = round(w * max_height / h)
        h = max_height
    w = max(2, w // 2 * 2)
    h = max(2, h // 2 * 2)
    return (w, h)


def render_segment(ff, seg, out, width, height, fps):
    """渲染单个片段到统一分辨率的 CFR mp4（视频缩放裁剪 + 图片 Ken Burns）。"""
    kind, path, start, dur = seg
    if kind == "image":
        frames = max(2, round(dur * fps))
        vf = (
            f"scale={width}:{height}:force_original_aspect_ratio=increase,"
            f"crop={width}:{height},"
            f"zoompan=z='min(1.0+0.0008*on,1.15)':d={frames}:s={width}x{height}:fps={fps}:"
            f"x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)',"
            f"trim=duration={dur:.2f},setpts=PTS-STARTPTS,fps={fps},format=yuv420p"
        )
        cmd = [ff, "-y", "-loop", "1", "-i", path, "-t", f"{dur:.2f}",
               "-vf", vf, "-an",
               "-c:v", "libx264", "-crf", "18", "-preset", "veryfast",
               "-pix_fmt", "yuv420p", "-r", str(fps), out]
    else:
        vf = (
            f"scale={width}:{height}:force_original_aspect_ratio=increase,"
            f"crop={width}:{height},fps={fps},format=yuv420p"
        )
        cmd = [ff, "-y", "-ss", f"{start:.2f}", "-t", f"{dur:.2f}", "-i", path,
               "-vf", vf, "-an",
               "-c:v", "libx264", "-crf", "18", "-preset", "veryfast",
               "-pix_fmt", "yuv420p", "-r", str(fps), out]
    run(cmd, timeout=900)


def xfade_concat(ff, seg_files, bg, xfade):
    """把标准片段用 xfade 串成一条背景视频。"""
    if len(seg_files) == 1:
        run([ff, "-y", "-i", seg_files[0], "-c", "copy", bg], timeout=600)
        return bg
    durs = [get_duration(ff, f) for f in seg_files]
    cmd = [ff, "-y"]
    for f in seg_files:
        cmd += ["-i", f]
    filters = [f"[{i}:v]settb=AVTB[v{i}]" for i in range(len(seg_files))]
    cum = durs[0]
    prev = "[v0]"
    for i in range(1, len(seg_files)):
        off = max(0.0, cum - i * xfade)
        outl = f"[xf{i}]"
        filters.append(
            f"{prev}[v{i}]xfade=transition=fade:duration={xfade}:offset={off:.2f}{outl}"
        )
        prev = outl
        cum += durs[i]
    fg = _write_fg(";".join(filters), "mtv_fg")
    cmd += ["-/filter_complex", fg, "-map", prev,
            "-c:v", "libx264", "-crf", "18", "-preset", "veryfast",
            "-pix_fmt", "yuv420p", bg]
    run(cmd, timeout=1800)
    return bg


def mux_audio(ff, bg, audio_path, out_path):
    """阶段1：把背景视频与音频合成（不烧字幕），产出“含音乐、无字幕”的中间文件。"""
    run([ff, "-y", "-i", bg, "-i", audio_path,
         "-map", "0:v", "-map", "1:a?",
         "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
         "-shortest", "-movflags", "+faststart", out_path],
        timeout=600)


def add_subtitles_title(ff, intermediate, timed_lyrics, song_title, out_path,
                        width, height):
    """阶段2：在“含音乐无字幕”的中间文件上叠加
       (a) 底部手写体字幕（半透明灰挡板，字号随分辨率自适应，时间由 ASR 精确给出）
       (b) 中央歌名（手写体、32px、5s 后 alpha 淡出）
    输出最终 MTV。
    """
    # (a) 字幕
    sub_text = " ".join(t for _, _, t in timed_lyrics)
    sub_font, sub_name = resolve_font(handwriting=True, text=sub_text)
    sub_size = resolve_fontsize(height)
    sub_dt = build_drawtext_chain(timed_lyrics, width, height, sub_font, sub_size)

    # (b) 歌名（中央、手写体、32px、5s 后淡出）
    title_dt = ""
    title_text = (song_title or "").strip()
    if title_text:
        tfont, tname = resolve_font(handwriting=True, text=title_text)
        title_dt = (
            f"drawtext=text='{esc_drawtext(title_text)}'"
            f":fontfile='{tfont}'"
            f":fontcolor=0xFFFFFF"
            f":fontsize=32"
            f":box=1:boxcolor=0x000000@0.4:boxborderw=10"
            f":x=(w-text_w)/2:y=(h-text_h)/2"
            f":alpha='if(lte(t,5),1,max(0,1-(t-5)/1))'"
        )
        print(f"[build] 歌名：{title_text}（字体 {tname} 32px，5s 后淡出）")

    # 组合滤镜链：[0:v]字幕链,歌名链[vout]
    if sub_dt and title_dt:
        fg = f"[0:v]{sub_dt},{title_dt}[vout]"
    elif sub_dt:
        fg = f"[0:v]{sub_dt}[vout]"
    elif title_dt:
        fg = f"[0:v]{title_dt}[vout]"
    else:
        fg = f"[0:v]copy[vout]"

    fg_path = _write_fg(fg, "mtv_sub")
    cmd = [ff, "-y", "-i", intermediate, "-/filter_complex", fg_path,
           "-map", "[vout]", "-map", "0:a?",
           "-c:v", "libx264", "-preset", "medium", "-crf", "20",
           "-pix_fmt", "yuv420p",
           "-c:a", "copy", "-movflags", "+faststart", out_path]
    run(cmd, timeout=1800)
    print(f"[build] 字幕字体：{sub_name}（{sub_size}px），共 {len(timed_lyrics)} 句")


def build_mtv(audio_path, media_paths, timed_lyrics, out_path,
              song_title="", width=0, height=0, fps=25, xfade=0.8,
              workdir=None, video_chunk=25.0, image_dur=10.0, max_height=0):
    ff = get_ffmpeg()
    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    workdir = workdir or tempfile.mkdtemp(prefix="mtvwork_")
    os.makedirs(workdir, exist_ok=True)

    audio_dur = get_duration(ff, audio_path)
    if not audio_dur or audio_dur <= 0:
        raise RuntimeError(f"无法读取音频时长：{audio_path}")

    videos = [m for m in media_paths
              if m.lower().endswith(VID_EXT) and _has_video_stream(ff, m)]
    images = [m for m in media_paths if m.lower().endswith(IMG_EXT)]
    vdur = {v: get_duration(ff, v) for v in videos}

    # 分辨率：未显式指定（width/height<=0）则自动跟随素材最大分辨率
    if width <= 0 or height <= 0:
        width, height = detect_resolution(ff, media_paths, max_height)
    print(f"[plan] 输出分辨率 {width}x{height}@{fps}｜音频 {audio_dur:.1f}s｜"
          f"视频 {len(videos)} 个｜图片 {len(images)} 张")
    segs = plan_segments(videos, images, audio_dur + 8.0, vdur,
                         video_chunk=video_chunk, image_dur=image_dur, xfade=xfade)
    if not segs:
        raise RuntimeError("没有可用素材")
    print(f"[plan] 片段数 {len(segs)}（视频 {sum(1 for s in segs if s[0]=='video')}，"
          f"图片 {sum(1 for s in segs if s[0]=='image')}）")

    seg_files = []
    for i, s in enumerate(segs):
        f = os.path.join(workdir, f"seg{i:03d}.mp4")
        print(f"  片段 {i+1}/{len(segs)}: {s[0]} {os.path.basename(s[1])} +{s[2]:.0f}s/{s[3]:.0f}s")
        render_segment(ff, s, f, width, height, fps)
        seg_files.append(f)

    bg = os.path.join(workdir, "bg.mp4")
    xfade_concat(ff, seg_files, bg, xfade)

    # 阶段1：合成“含音乐、无字幕”的中间文件
    intermediate = os.path.join(workdir, "mtv_intermediate.mp4")
    mux_audio(ff, bg, audio_path, intermediate)
    print(f"[stage1] 已生成（含音乐、无字幕）：{os.path.abspath(intermediate)}")

    # 阶段2：在此基础上叠加 ASR 精确时间字幕 + 歌名（淡出）
    add_subtitles_title(ff, intermediate, timed_lyrics, song_title,
                        out_path, width, height)
    print(f"[stage4] 已完成（含字幕+歌名）：{os.path.abspath(out_path)}")
    return out_path
