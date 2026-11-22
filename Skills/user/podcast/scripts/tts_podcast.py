#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
tts_podcast.py — 把"双人对话播客脚本"(markdown) 通过 TTS 生成男女双声道语音 +
精确的逐句字幕时间轴，无需 ASR。

流程：
  1. 解析 markdown -> 有序 (speaker, text) 轮次（David=男, Emma=女）
  2. 用 edge_tts 逐轮合成（女声=Emma 音色, 男声=David 音色）
  3. 拼接为完整音频，并按每轮实测时长构造字幕段（{start,end,speaker,text}）
  4. 输出：
       <workdir>/tts_full.wav        完整 TTS 音频（24k 单声道）
       <workdir>/segments.json       [{start,end,speaker,text}, ...]（可直接喂 --proofread-json）
       <workdir>/intro_end.txt       片头(开始一段)结束秒数（用于背景音乐淡出）
       <workdir>/script_clean.txt    纯文本脚本（备查）

用法：
  python tts_podcast.py --script "脚本.md" --workdir <dir> \
      [--emma-voice zh-CN-XiaoxiaoNeural] [--david-voice zh-CN-YunxiNeural]
"""
import argparse, asyncio, json, os, re, sys, subprocess, wave
import edge_tts

FF = r"C:/Users/zhuxi/AppData/Local/Microsoft/WinGet/Packages/Gyan.FFmpeg_Microsoft.Winget.Source_8wekyb3d8bbwe/ffmpeg-8.1.1-full_build/bin/ffmpeg.exe"

EMMA_DEFAULT = "zh-CN-XiaoxiaoNeural"   # 温柔女声
DAVID_DEFAULT = "zh-CN-YunxiNeural"     # 年轻男声

# ---------- 1. 解析 ----------
def parse_script(path):
    """返回 [(speaker, text, lineno), ...]，lineno 用于定位片头边界。"""
    raw = open(path, encoding="utf-8").read()
    lines = raw.splitlines()
    part1_header = None
    turns = []
    for idx, ln in enumerate(lines):
        s = ln.strip()
        if not s:
            continue
        if s.startswith("#"):
            # 第一个“第X部分”标题 = 片头/正式内容的分界
            if part1_header is None and "部分" in s:
                part1_header = idx
            continue
        if s.startswith("**节目") or "节目：午后翻书" in s:
            continue
        # 清洗该行
        cl = s.replace("**", "")
        cl = re.sub(r"【[^】]*】", "", cl)
        cl = re.sub(r"（[^）]*）", "", cl).strip()
        if not cl:
            continue
        parts = re.split(r"(David|Emma)：", cl)
        for i in range(1, len(parts) - 1, 2):
            sp = parts[i].strip()
            txt = parts[i + 1].strip()
            if not txt:
                continue
            turns.append((sp, txt, idx))
    return turns, part1_header


def split_sentences(txt):
    """按句末标点切句，保留标点。"""
    segs = re.split(r"(?<=[。！？!?；;])", txt)
    return [s.strip() for s in segs if s.strip()]


# 断句用到的标点集合（中文 + 英文，断句只断在这些符号上）
_PUNCT = "。！？；：，、…—！？!?;:, ·"


def _hard_break(s, max_chars):
    """无标点可断时的兜底：按 max_chars 硬切。"""
    return [s[i:i + max_chars] for i in range(0, len(s), max_chars)]


def _break_long(clause, max_chars):
    """clause 长度 > max_chars 且内部无主要标点时，尝试在 、， 处断；否则硬切。"""
    for brk in ("、", "，"):
        if brk in clause:
            parts = clause.split(brk)
            res, cur = [], ""
            for i, p in enumerate(parts):
                piece = p + (brk if i < len(parts) - 1 else "")
                if len(cur) + len(piece) <= max_chars:
                    cur += piece
                else:
                    if cur:
                        res.append(cur)
                    cur = piece
            if cur:
                res.append(cur)
            if any(len(x) > max_chars for x in res):
                flat = []
                for x in res:
                    flat.extend(_hard_break(x, max_chars) if len(x) > max_chars else [x])
                return flat
            return res
    return _hard_break(clause, max_chars)


def split_subtitles(text, max_chars=24):
    """把一段文本断成若干 ≤max_chars 的行，只在标点符号处断句。

    返回行列表（每行不含换行符）。断句严格发生在标点（。！？；：，、等）上；
    若无标点可断（极少见）才硬切兜底。
    """
    if not text:
        return []
    clauses = re.findall(r"[^" + re.escape(_PUNCT) + r"]+[" + re.escape(_PUNCT) + r"]?", text)
    clauses = [c for c in clauses if c.strip()]
    lines, cur = [], ""
    for c in clauses:
        if len(c) > max_chars:
            # 仅因尾部标点而超 1~2 字：保留整句（仍断在标点，满足“断句在标点”的硬规则）
            if len(c) <= max_chars + 2 and c[-1] in _PUNCT:
                if cur:
                    lines.append(cur)
                    cur = ""
                lines.append(c)
                continue
            if cur:
                lines.append(cur)
                cur = ""
            parts = _break_long(c, max_chars)
            for p in parts[:-1]:
                lines.append(p)
            cur = parts[-1] if parts else ""
            continue
        if len(cur) + len(c) <= max_chars:
            cur += c
        else:
            if cur:
                lines.append(cur)
            cur = c
    if cur:
        lines.append(cur)
    # 兜底：仍超长的行，仅当行尾“非标点”（真溢出）才硬切；行尾是标点则保留（断在标点优先）
    out = []
    for ln in lines:
        if len(ln) <= max_chars or (ln and ln[-1] in _PUNCT):
            out.append(ln)
        else:
            out.extend(_hard_break(ln, max_chars))
    return out


def distribute_timing(lines, start, dur):
    """把一段时长 dur 按各行字数比例分配给各行，返回 [(s,e), ...]。"""
    total = sum(len(x) for x in lines) or 1
    res, cs = [], start
    for ln in lines:
        d = dur * len(ln) / total
        res.append((round(cs, 3), round(cs + d, 3)))
        cs += d
    return res



# ---------- 2. TTS ----------
async def tts_one(text, voice, out_wav):
    for attempt in range(3):
        try:
            comm = edge_tts.Communicate(text, voice)
            await comm.save(out_wav)
            return True
        except Exception as e:
            if attempt == 2:
                raise
            await asyncio.sleep(2)
    return False


def wav_duration(wav):
    with wave.open(wav, "rb") as w:
        fr = w.getframerate()
        n = w.getnframes()
    return n / fr if fr else 0.0


def normalize(wav_in, wav_out):
    subprocess.run([FF, "-y", "-i", wav_in, "-ar", "24000", "-ac", "1",
                    "-c:a", "pcm_s16le", wav_out], check=True,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--script", required=True)
    ap.add_argument("--workdir", required=True)
    ap.add_argument("--emma-voice", default=EMMA_DEFAULT)
    ap.add_argument("--david-voice", default=DAVID_DEFAULT)
    ap.add_argument("--max-chars", type=int, default=24,
                    help="每条字幕最多字数（默认24），断句只在标点处")
    ap.add_argument("--out-audio", default=None)
    args = ap.parse_args()

    os.makedirs(args.workdir, exist_ok=True)
    turns, part1_header = parse_script(args.script)
    if not turns:
        print("[err] 未解析出任何对话轮次", file=sys.stderr)
        sys.exit(1)
    print(f"[parse] 共 {len(turns)} 轮对话；片头分界行={part1_header}")

    # TTS 每轮
    seg_paths = []
    turn_texts = []
    for idx, (sp, txt, _ln) in enumerate(turns):
        voice = args.emma_voice if sp == "Emma" else args.david_voice
        raw = os.path.join(args.workdir, f"t_{idx:03d}.wav")
        ok = asyncio.run(tts_one(txt, voice, raw))
        if not ok:
            print(f"[err] 第 {idx+1} 轮 TTS 失败", file=sys.stderr)
            sys.exit(1)
        norm = os.path.join(args.workdir, f"n_{idx:03d}.wav")
        normalize(raw, norm)
        dur = wav_duration(norm)
        seg_paths.append((norm, dur))
        turn_texts.append((sp, txt, dur))
        print(f"  [{idx+1:02d}/{len(turns)}] {sp} {dur:6.2f}s  {txt[:24]}...")

    total = sum(d for _, d in seg_paths)
    print(f"[tts] 总时长 {total:.2f}s ({total/60:.1f}min)")

    # 拼接
    listfile = os.path.join(args.workdir, "concat.txt")
    with open(listfile, "w", encoding="utf-8") as f:
        for p, _ in seg_paths:
            f.write(f"file '{os.path.abspath(p)}'\n")
    out_audio = args.out_audio or os.path.join(args.workdir, "tts_full.wav")
    subprocess.run([FF, "-y", "-f", "concat", "-safe", "0", "-i", listfile,
                    "-c", "copy", out_audio], check=True,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    # 构造字幕段：每轮按标点断成 ≤max_chars 的短句，按字数比例分配时间
    segments = []
    t0 = 0.0
    intro_end = None
    # 片头轮次 = 来自“第一部分”标题之前的行
    if part1_header is None:
        intro_count = len(turn_texts)  # 无标记则整体当片头（保守）
    else:
        intro_count = sum(1 for (_, _, ln) in turns if ln < part1_header)
    for idx, (sp, txt, dur) in enumerate(turn_texts):
        lines = split_subtitles(txt, args.max_chars)
        if not lines:
            lines = [txt]
        times = distribute_timing(lines, t0, dur)
        for ln, (cs, ce) in zip(lines, times):
            segments.append({
                "start": cs,
                "end": ce,
                "speaker": sp,
                "text": ln,
            })
        t0 += dur
        if idx == intro_count - 1:
            intro_end = t0

    # 片头背景乐淡出点 = 片头最后一轮结束时间
    if intro_end is None or intro_end < 5:
        intro_end = min(35.0, total * 0.25)

    seg_json = os.path.join(args.workdir, "segments.json")
    json.dump(segments, open(seg_json, "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    with open(os.path.join(args.workdir, "intro_end.txt"), "w", encoding="utf-8") as f:
        f.write(f"{intro_end:.3f}")
    with open(os.path.join(args.workdir, "script_clean.txt"), "w", encoding="utf-8") as f:
        for sp, txt, _ in turn_texts:
            f.write(f"{sp}：{txt}\n")

    print(f"[out] 音频  -> {out_audio} ({total:.2f}s)")
    print(f"[out] 字幕  -> {seg_json} ({len(segments)} 段)")
    print(f"[out] 片头区间 -> 0 ~ {intro_end:.2f}s（背景乐淡出点）")


if __name__ == "__main__":
    main()
