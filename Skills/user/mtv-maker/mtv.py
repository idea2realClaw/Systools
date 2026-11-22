#!/usr/bin/env python3
"""MTV Maker 命令行入口。
用法示例：
  python3 mtv.py --song "I Will Always Love You" --artist "Whitney Houston" \
                 --theme "Dolly Parton" --out ~/Desktop/MyMTV.mp4
默认输出到 ~/WorkBuddy/mtv/，临时文件在 ~/WorkBuddy/mtv/.tmp/
"""
import os
import sys
import re
import argparse
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "scripts"))

import media
import asr
import build  # noqa

# 默认输出与临时目录（WorkBuddy 工作区下）
MTV_DIR = os.path.expanduser("~/ClawData/WorkBuddy/mtv")
TMP_DIR = os.path.join(MTV_DIR, ".tmp")


def parse_song(song, artist):
    """从 'Artist - Title' 或分别传入的参数解析歌手与歌名。"""
    if artist:
        return artist.strip(), song.strip()
    if " - " in song:
        a, t = song.split(" - ", 1)
        return a.strip(), t.strip()
    return "", song.strip()


def safe_name(s: str) -> str:
    s = re.sub(r"[^\w\-一-龥 ]+", "", s).strip().replace(" ", "_")
    return s or "MTV"


def main():
    ap = argparse.ArgumentParser(description="自动制作 MTV 音乐视频（支持任意分辨率，默认跟随素材）")
    ap.add_argument("--song", required=True, help="歌曲名（可含 '歌手 - 歌名'）")
    ap.add_argument("--artist", default="", help="歌手（可选）")
    ap.add_argument("--theme", default="", help="视频元素/主题（如人物、地点、风格）")
    ap.add_argument("--audio", default="", help="已有音频路径或 URL（跳过下载）")
    ap.add_argument("--images", default="", help="已有图片目录（跳过素材搜集）")
    ap.add_argument("--videos", default="", help="已有视频片段目录（与图片混排）")
    ap.add_argument("--lyrics", default="", help="已有歌词文件（.lrc 或文本）")
    ap.add_argument("--song-title", default="",
                    help="视频中央显示的歌名文字（默认：歌名·歌手）")
    ap.add_argument("--no-asr", action="store_true",
                    help="跳过 ASR 歌词识别，改用整首时长均分（调试用）")
    ap.add_argument("--asr-model", default="tiny",
                    help="Whisper 模型，默认 tiny（可 base/small 提升精度但更慢）")
    ap.add_argument("--out", default="", help="输出 mp4 路径，默认 ~/ClawData/WorkBuddy/mtv/<歌名>.mp4")
    ap.add_argument("--width", type=int, default=0, help="输出宽度，0=自动跟随素材")
    ap.add_argument("--height", type=int, default=0, help="输出高度，0=自动跟随素材")
    ap.add_argument("--max-height", type=int, default=0,
                    help="自动分辨率时的最大高度上限，0=不限制（如 1080 / 2160）")
    ap.add_argument("--fps", type=int, default=25)
    ap.add_argument("--workdir", default="", help="临时目录，默认 ~/ClawData/WorkBuddy/mtv/.tmp")
    ap.add_argument("--no-video", action="store_true", help="不自动下载主题视频，只用图片")
    args = ap.parse_args()

    os.makedirs(MTV_DIR, exist_ok=True)
    os.makedirs(TMP_DIR, exist_ok=True)
    work = args.workdir or TMP_DIR
    os.makedirs(work, exist_ok=True)
    img_dir = os.path.join(work, "images")
    vid_dir = os.path.join(work, "video")
    audio_dir = os.path.join(work, "audio")

    out = args.out or os.path.join(MTV_DIR, f"{safe_name(args.song)}.mp4")

    # 1) 音频
    if args.audio:
        is_url = args.audio.startswith("http")
        audio = args.audio if os.path.exists(args.audio) else media.download_audio(
            args.audio, audio_dir, is_url=is_url)
    else:
        audio = media.download_audio(args.song, audio_dir, is_url=False)
    print(f"[audio] 使用：{audio}")

    # 2) 素材：优先用户目录，否则按主题自动下载视频 + 搜图
    media_paths = []
    if args.videos and os.path.isdir(args.videos):
        for f in sorted(os.listdir(args.videos)):
            if f.lower().endswith((".mp4", ".mov", ".mkv", ".webm", ".m4v")):
                media_paths.append(os.path.join(args.videos, f))
    if args.images and os.path.isdir(args.images):
        for f in sorted(os.listdir(args.images)):
            if f.lower().endswith((".png", ".jpg", ".jpeg", ".webp", ".bmp", ".gif")):
                media_paths.append(os.path.join(args.images, f))

    if not media_paths:
        theme = args.theme or args.song
        if not args.no_video:
            v = media.download_video(theme, vid_dir)
            if v:
                print(f"[video] 使用：{v}")
                media_paths.append(v)
        imgs = media.gather_images(theme, img_dir, count=12)
        print(f"[images] 获取 {len(imgs)} 张")
        media_paths += imgs

    if not media_paths:
        raise SystemExit("没有任何可用素材，无法继续。")

    # 3) 歌词（官方文本，用于保证“歌词精确性”）
    if args.lyrics and os.path.exists(args.lyrics):
        lyrics_lines = media.parse_lyrics_file(args.lyrics)
    else:
        artist, title = parse_song(args.song, args.artist)
        lyrics_lines = media.fetch_lyrics(artist, title)
    if not lyrics_lines:
        print("[warn] 未获取到歌词，将使用主题占位文字作为字幕。")
        lyrics_lines = [args.theme or args.song or "MTV",
                        "（无歌词：请通过 --lyrics 提供）"]
    print(f"[lyrics] 官方歌词 {len(lyrics_lines)} 行")

    # 3.5) 歌词识别（ASR）：从真实音频得到逐句时间戳，保证“时间精确性”
    if args.no_asr:
        print("[asr] 已跳过 ASR（--no-asr），将按时长均分")
        from ffmpeg_util import get_ffmpeg, get_duration
        d = get_duration(get_ffmpeg(), audio) or 0.0
        n = max(1, len(lyrics_lines))
        timed_lyrics = [(i * d / n, (i + 1) * d / n - 0.25, t)
                        for i, t in enumerate(lyrics_lines)]
    else:
        timed_lyrics = asr.recognize_lyrics(audio, text_lines=lyrics_lines,
                                            model=args.asr_model, workdir=work)
    print(f"[asr] 定时字幕 {len(timed_lyrics)} 句")

    # 歌名（中央显示，手写体 32px，5s 后淡出）
    artist, title = parse_song(args.song, args.artist)
    song_title = args.song_title or (f"{title} · {artist}" if artist else title)

    # 4) 合成
    out = build.build_mtv(audio, media_paths, timed_lyrics, out,
                          song_title=song_title,
                          width=args.width, height=args.height, fps=args.fps,
                          max_height=args.max_height, workdir=work)
    print("\n✅ MTV 已生成：")
    print(out)


if __name__ == "__main__":
    main()
