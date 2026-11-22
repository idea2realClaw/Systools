"""ASR transcription + subtitle proofreading.

Primary path: faster-whisper (CTranslate2 int8 CPU, fast, word timestamps).
Fallback: openai-whisper CLI. If neither is installed the caller is told how to
install; the pipeline can still run with a pre-supplied ASR JSON (--asr-json)
or a proofread JSON (--proofread-json).

Proofreading policy (per skill spec):
- If precise subtitles are supplied (--subs): cross-check ASR vs precise.
  * precise subs WITH times  -> use precise text+times, but inherit the speaker
    label from the overlapping ASR segment (speaker comes from the audio).
  * precise subs text-ONLY    -> keep ASR timing, replace text with precise lines
    distributed across ASR boundaries (like mtv-maker _align_official).
- If no precise subs: clean the ASR text (collapse dup tokens, normalise
  spaces, add terminal punctuation) and let the agent do a semantic pass.
"""
import os
import re
import json
import shutil
import subprocess
import tempfile


# ---------------------------------------------------------------------------
# Whisper backends
# ---------------------------------------------------------------------------
def _candidate_whisper_cli():
    bins = []
    p = shutil.which("whisper")
    if p:
        bins.append(p)
    return bins


def transcribe(audio_path, model="small", workdir=None, language=None):
    """Transcribe audio -> list of (start, end, text) in seconds.

    Uses faster-whisper if importable, else the whisper CLI. Returns [] on
    total failure (caller falls back to --asr-json / even distribution).
    """
    workdir = workdir or tempfile.mkdtemp(prefix="podasr_")
    os.makedirs(workdir, exist_ok=True)

    # 1) faster-whisper (preferred)
    try:
        import faster_whisper  # noqa: F401
        return _transcribe_faster_whisper(audio_path, model, workdir, language)
    except Exception as e:
        print(f"[asr] faster-whisper 不可用（{e}），尝试 whisper CLI")

    # 2) whisper CLI
    for binp in _candidate_whisper_cli():
        srt = os.path.join(workdir, "asr.srt")
        cmd = [binp, audio_path, "--model", model,
               "--output_format", "srt", "--output_dir", workdir]
        if language:
            cmd += ["--language", language]
        print(f"[asr] Whisper CLI 识别中（{binp} model={model}）…")
        try:
            r = subprocess.run(cmd, capture_output=True, text=True, timeout=3600)
        except Exception as ex:
            print(f"[asr] {binp} 失败：{ex}")
            continue
        if os.path.exists(srt):
            segs = parse_srt(srt)
            if segs:
                return segs
    print("[asr] 两种 Whisper 后端均不可用，请安装 faster-whisper 或 whisper。")
    return []


def _transcribe_faster_whisper(audio_path, model, workdir, language):
    from faster_whisper import WhisperModel
    print(f"[asr] faster-whisper 识别中（model={model}）…")
    m = WhisperModel(model, device="cpu", compute_type="int8")
    kw = dict(vad_filter=False)  # VAD drops sung/slow speech; keep all
    if language:
        kw["language"] = language
    segs, _ = m.transcribe(audio_path, word_timestamps=True, **kw)
    out = []
    for s in segs:
        t = (s.text or "").strip()
        if t:
            out.append((float(s.start), float(s.end), t))
    return out


# ---------------------------------------------------------------------------
# SRT / subtitle parsing
# ---------------------------------------------------------------------------
def _frac_sec(fs):
    """Fraction string -> seconds, scaled by the number of digits.

    SRT/TTML allow 1..3 fractional digits and all of them mean the same thing:
      "3"  -> 0.3s     "30" -> 0.30s     "300" -> 0.300s
    Dividing by a hard-coded 1000 is a classic off-by-10 bug ("30" -> 0.03s).
    """
    n = int(fs)
    return n / (10 ** len(fs))


def _parse_time(line):
    m = re.search(
        r"(\d{1,2}):(\d{2}):(\d{2})[,.](\d{1,3})\s*-->\s*"
        r"(\d{1,2}):(\d{2}):(\d{2})[,.](\d{1,3})", line)
    if m:
        h1, m1, s1, f1, h2, m2, s2, f2 = m.groups()
        s = int(h1) * 3600 + int(m1) * 60 + int(s1) + _frac_sec(f1)
        e = int(h2) * 3600 + int(m2) * 60 + int(s2) + _frac_sec(f2)
        return s, e
    m2 = re.search(
        r"(\d{1,2}):(\d{2})[,.](\d{1,3})\s*-->\s*(\d{1,2}):(\d{2})[,.](\d{1,3})", line)
    if m2:
        m1, s1, f1, m2_, s2, f2 = m2.groups()
        s = int(m1) * 60 + int(s1) + _frac_sec(f1)
        e = int(m2_) * 60 + int(s2) + _frac_sec(f2)
        return s, e
    return 0.0, 0.0


def parse_srt(path):
    with open(path, encoding="utf-8", errors="ignore") as f:
        raw = f.read()
    out = []
    for block in re.split(r"\n\s*\n", raw.strip()):
        lines = [l for l in block.strip().splitlines() if l.strip()]
        if len(lines) < 2:
            continue
        time_line = next((l for l in lines if "-->" in l), None)
        if not time_line:
            continue
        s, e = _parse_time(time_line)
        txt = " ".join(l.strip() for l in lines
                       if "-->" not in l and not l.strip().isdigit()).strip()
        if txt:
            out.append((s, e, txt))
    return out


def parse_precise_subs(path):
    """Parse precise subtitles.

    Returns (has_times, items) where items is either
      [(start, end, text), ...]  when has_times is True, or
      [text, text, ...]          when only text is present (e.g. a plain .txt).
    """
    ext = os.path.splitext(path)[1].lower()
    if ext in (".srt",):
        segs = parse_srt(path)
        if segs:
            return True, segs
        # fall through to text-only
    with open(path, encoding="utf-8", errors="ignore") as f:
        lines = [l.strip() for l in f.read().splitlines() if l.strip()]
    return False, lines


# ---------------------------------------------------------------------------
# Proofreading
# ---------------------------------------------------------------------------
_CJK = re.compile(r"[一-鿿]")


def clean_text(t):
    """Light automatic cleanup of an ASR line."""
    t = re.sub(r"\s+", " ", t).strip()
    # collapse repeated adjacent tokens (ASR stutter)
    toks = t.split(" ")
    out = []
    for w in toks:
        if not out or out[-1] != w:
            out.append(w)
    t = " ".join(out)
    # CJK run without terminal punctuation -> add 。
    if _CJK.search(t) and not t[-1] in "。！？!?，,、」”：":
        t = t + "。"
    return t


def proofread(asr_segs, precise_path=None, language=None):
    """Return final list of (start, end, text).

    - precise subs with times: use their text+times, speaker inherited later
      from overlapping ASR segment.
    - precise subs text-only: keep ASR timing, replace text with precise lines.
    - no precise: clean ASR text, keep ASR timing.
    """
    if precise_path and os.path.exists(precise_path):
        has_times, items = parse_precise_subs(precise_path)
        if has_times:
            print(f"[proof] 使用精确字幕（含时间，{len(items)} 句）作为文本与时间基准")
            return [(s, e, clean_text(t)) for (s, e, t) in items]
        else:
            print(f"[proof] 精确字幕为纯文本（{len(items)} 行），按 ASR 时间边界铺开")
            return _align_official(items, asr_segs)
    # no precise subs
    return [(s, e, clean_text(t)) for (s, e, t) in asr_segs]


def _align_official(text_lines, segs):
    """Distribute precise text lines across ASR time boundaries."""
    n = len(text_lines)
    if n == 0:
        return []
    t0 = segs[0][0]
    t1 = segs[-1][1]
    span = max(0.1, t1 - t0)
    step = span / n
    out = []
    for i, line in enumerate(text_lines):
        s = t0 + i * step
        e = min(t1, s + step - 0.2)
        out.append((s, e, clean_text(line)))
    return out
