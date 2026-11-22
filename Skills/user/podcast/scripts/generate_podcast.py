#!/usr/bin/env python3
"""Generate a vertical (720x1000) video podcast from a single audio file.

Pipeline:
  1. (optional) trim a leading "由AI生成" boilerplate intro
  2. ASR the (trimmed) audio with faster-whisper  -> segments (start,end,text)
     (or load precomputed --asr-json / --proofread-json)
  3. proofread: cross-check against precise --subs when supplied, else clean ASR
  4. label speakers by pitch (female->Emma, male->David)
  5. render subtitles (Emma：/David：) + animated waveform + 'now speaking' glow
  6. compose to 720x1000 mp4

Two-step workflow (recommended): run once to get a draft SRT/JSON, have the
agent (or human) proofread it, then re-run with --proofread-json for the final.
"""
import sys
import os
import re
import json
import tempfile
import shutil
import subprocess

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import utils
import asr
import speaker
import subtitles
import video

BOILERPLATE = re.compile(
    r"由\s*a\.?i\s*生成|由人工智能|本音频由|人工智能生成|generated\s+by\s+a\.?i|"
    r"由机器|ai\s*配音|本视频由.*生成", re.I)


def _load_segments_json(path):
    """Load [start,end,text] or {'segments':[...]} or {'start','end','text'}."""
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    if isinstance(data, dict):
        data = data.get("segments", [])
    out = []
    for it in data:
        if isinstance(it, (list, tuple)) and len(it) >= 3:
            out.append((float(it[0]), float(it[1]), str(it[2])))
        elif isinstance(it, dict):
            out.append((float(it["start"]), float(it["end"]), str(it["text"])))
    return out


def _load_proofread_json(path):
    """Load fully-corrected segments: {start,end,speaker,text}.

    Returns (segs, has_speaker) where segs is list of
    (start,end,text,speaker,is_female). speaker may be 'Emma'/'David'/'F'/'M'/
    'female'/'male'; if absent, gender is later detected from audio.
    """
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    if isinstance(data, dict):
        data = data.get("segments", [])
    out = []
    has_sp = True
    for it in data:
        s = float(it["start"]); e = float(it["end"]); t = str(it["text"])
        sp = str(it.get("speaker", "")).strip()
        if not sp:
            has_sp = False
            out.append((s, e, t, "", None))
        else:
            fem = sp.lower() in ("emma", "f", "female", "女")
            name = "Emma" if fem else "David"
            out.append((s, e, t, name, fem))
    return out, has_sp


def detect_boilerplate_trim(segs):
    """Return trim_end (sec) cutting consecutive leading boilerplate segments."""
    for i, (s, e, t) in enumerate(segs):
        if not BOILERPLATE.search(t):
            return segs[i][0] if i > 0 else 0.0, i
        # keep scanning while boilerplate continues
    return segs[-1][1] if segs else 0.0, len(segs)


def shift_segments(segs, delta):
    return [(max(0.0, s - delta), e - delta, t) for (s, e, t) in segs]


def simplify_segments(labelled):
    """把字幕文本转成简体中文（OpenCC t2s）；缺包则原样返回。"""
    try:
        from opencc import OpenCC
        cc = OpenCC('t2s')
    except Exception as e:
        print(f"[simplify] 未安装 opencc（{e}），字幕保持原样")
        return labelled
    out = [(s, e, cc.convert(t), sp, fem) for (s, e, t, sp, fem) in labelled]
    print(f"[simplify] 字幕已转简体：{len(out)} 段")
    return out


def main():
    import argparse
    ap = argparse.ArgumentParser(description="Make a 720x1000 video podcast.")
    ap.add_argument("--audio", required=True, help="input audio (mp3/wav/m4a/...)")
    ap.add_argument("--out", default=None, help="output mp4 (default <audio>_podcast.mp4)")
    ap.add_argument("--workdir", default=None, help="intermediate dir")
    ap.add_argument("--width", type=int, default=720)
    ap.add_argument("--height", type=int, default=1000)
    ap.add_argument("--fps", type=int, default=30)
    ap.add_argument("--model", default="small", help="faster-whisper model")
    ap.add_argument("--language", default=None, help="e.g. zh / en")
    ap.add_argument("--asr-json", default=None, help="precomputed [s,e,text] segments")
    ap.add_argument("--proofread-json", default=None,
                    help="fully corrected {start,end,speaker,text} segments")
    ap.add_argument("--subs", default=None,
                    help="precise subtitles (.srt or .txt) for proofreading")
    ap.add_argument("--trim-intro", type=float, default=None,
                    help="seconds to cut from the start (skip auto-detect)")
    ap.add_argument("--no-trim", action="store_true", help="never cut an intro")
    ap.add_argument("--font", default="simhei.ttf", help="font for subtitles/chips")
    ap.add_argument("--emma", default="Emma")
    ap.add_argument("--david", default="David")
    ap.add_argument("--draft", action="store_true",
                    help="only produce draft SRT/JSON for review, no video")
    ap.add_argument("--no-loudnorm", action="store_true")
    ap.add_argument("--no-simplify", action="store_true",
                    help="不把字幕转简体（默认转简体）")
    ap.add_argument("--no-merge", action="store_true",
                    help="不合并相邻同说话人片段（用于已在外部断好句的短字幕）")
    args = ap.parse_args()

    ff = utils.get_ffmpeg()
    audio = os.path.abspath(args.audio)
    stem = os.path.splitext(os.path.basename(audio))[0]
    workdir = args.workdir or tempfile.mkdtemp(prefix="podcast_")
    os.makedirs(workdir, exist_ok=True)
    if args.out:
        out_path = os.path.abspath(args.out)
    else:
        out_path = os.path.join(os.path.dirname(audio), f"{stem}_podcast.mp4")

    # copy font locally (ffmpeg/libass + PIL both need it next to cwd)
    font_rel = utils.ensure_font(workdir, os.path.splitext(args.font)[0])

    # ---- 1. get raw segments (text + timing), before trim ----
    if args.proofread_json:
        segs, has_sp = _load_proofread_json(args.proofread_json)
        # proofread_json already carries times + (maybe) speaker
        trim_start = 0.0
        if not args.no_trim and args.trim_intro is None:
            # still try to drop a boilerplate leading segment by time 0
            pass
    elif args.asr_json:
        segs = _load_segments_json(args.asr_json)
        print(f"[main] 载入 ASR JSON：{len(segs)} 段")
    else:
        raw = asr.transcribe(audio, model=args.model, workdir=workdir,
                             language=args.language)
        segs = raw
        print(f"[main] ASR 完成：{len(segs)} 段")

    # ---- 2. trim boilerplate intro ----
    trim_start = 0.0
    if args.proofread_json:
        trim_start = 0.0
    elif args.no_trim:
        trim_start = 0.0
    elif args.trim_intro is not None:
        trim_start = float(args.trim_intro)
    else:
        # auto-detect leading '由AI生成' segments
        t_end, n_cut = detect_boilerplate_trim(segs)
        if t_end > 0:
            trim_start = t_end
            print(f"[trim] 检测到片头废话，裁掉前 {trim_start:.2f}s（{n_cut} 段）")

    if trim_start > 0 and not args.proofread_json:
        trimmed_audio = os.path.join(workdir, "audio_trimmed.wav")
        cmd = [ff, "-y", "-ss", f"{trim_start:.3f}", "-i", audio,
               "-ac", "1", "-ar", "16000", trimmed_audio]
        utils.run(cmd, check=True)
        # drop segments that fall entirely inside the cut region, then shift
        segs = [(s, e, t) for (s, e, t) in segs if e > trim_start + 0.01]
        segs = shift_segments(segs, trim_start)
        audio_for_proc = trimmed_audio
    else:
        audio_for_proc = audio
        trimmed_audio = audio

    # ---- 3. proofread -> (start,end,text) ----
    if args.proofread_json:
        # segs already final; just ensure speaker present
        final = segs
    else:
        reviewed = asr.proofread(segs, precise_path=args.subs,
                                language=args.language)
        final = [(s, e, t) for (s, e, t) in reviewed]

    # ---- 4. speaker labelling by pitch ----
    if args.proofread_json and has_sp:
        # speaker already set in final (s,e,t,speaker,is_female)
        labelled = final
    else:
        base = [(s, e, t) for (s, e, t, *rest) in final]
        labels = speaker.detect_gender(ff, audio_for_proc, base, workdir=workdir)
        names, flat = speaker.assign_names(labels, args.emma, args.david)
        if flat:
            print("[warn] 声纹检测只识别出单一性别，请人工确认说话人分配")
        labelled = [(s, e, t, n, (l == "F"))
                    for (s, e, t), l, n in zip(base, labels, names)]

    # merge tiny same-speaker fragments for cleaner reading
    if args.no_merge:
        print("[merge] --no-merge：保留外部已断句的短字幕，不合并")
    else:
        labelled = subtitles.merge_segments(labelled)

    # ---- 5. draft output for review ----
    draft_srt = os.path.join(workdir, "draft.srt")
    subtitles.write_draft_srt(labelled, draft_srt)
    draft_json = os.path.join(workdir, "draft.json")
    with open(draft_json, "w", encoding="utf-8") as f:
        json.dump(
            [{"start": s, "end": e, "speaker": sp, "text": t}
             for (s, e, t, sp, fem) in labelled],
            f, ensure_ascii=False, indent=1)

    if args.draft:
        print(f"[draft] 已生成待校对草稿：\n  SRT : {draft_srt}\n  JSON: {draft_json}")
        print("[draft] 校对后可用 --proofread-json 重新生成成片")
        return

    # ---- 5.5 转简体（默认开启） ----
    if not args.no_simplify:
        labelled = simplify_segments(labelled)

    # ---- 6. subtitles + compose ----
    sub_file = os.path.join(workdir, "subs.ass")
    subtitles.build_ass(labelled, sub_file, width=args.width, height=args.height,
                        font_rel=font_rel, margin_bottom=130)

    cmd, out_path, dur = video.compose(
        ff, audio_for_proc, workdir, labelled,
        width=args.width, height=args.height, fps=args.fps,
        font_rel=font_rel, out_path=out_path,
        emma_name=args.emma, david_name=args.david,
        loudness=not args.no_loudnorm)

    print(f"[compose] 渲染中（{args.width}x{args.height} @ {args.fps}fps）…")
    r = subprocess.run(cmd, capture_output=True, text=True, cwd=workdir)
    if r.returncode != 0:
        print("[compose] ffmpeg 失败：")
        print((r.stderr or "")[-2000:])
        raise SystemExit(1)

    # verify
    d = utils.get_duration(ff, out_path)
    print(f"[done] 成片：{out_path}  (时长 {d:.1f}s)")
    print(f"[done] 草稿 SRT（供复核）：{draft_srt}")


if __name__ == "__main__":
    main()
