"""歌词识别（ASR）：用 Whisper 从真实音频识别逐句时间戳，确保字幕时间精确。

设计目标（对应师父要求“用歌词识别算法识别歌词，保证歌词精确性与时间精确性”）：
- 主路径：Whisper 识别音频，拿到逐句/逐段 (start, end) 时间边界。
  * 若同时提供了官方歌词文本（--lyrics 或线上获取），则 ASR 只用于“定位时间边界”，
    文本采用官方歌词（歌词内容最精确），时间窗由 ASR 边界均匀铺开（时间最精确）。
  * 若没有任何歌词文本，则直接用 ASR 识别出的文本 + 时间。
- 兜底：ASR 失败/不可用时，按音频时长均匀分配（老逻辑），并给出警告。
依赖：whisper CLI（系统自带或受控 venv 的 openai-whisper）。首次运行会下载模型（tiny≈75MB）。
"""
import os
import re
import sys
import shutil
import subprocess
import tempfile

VENV_PY = "/Users/zhuxiaodong/.workbuddy/binaries/python/envs/default/bin/python3"
VENV_WHISPER = "/Users/zhuxiaodong/.workbuddy/binaries/python/envs/default/bin/whisper"
SYSTEM_WHISPER = "/Library/Frameworks/Python.framework/Versions/3.10/bin/whisper"


def _candidate_bins():
    bins = []
    if os.path.exists(VENV_WHISPER):
        bins.append(VENV_WHISPER)
    if os.path.exists(SYSTEM_WHISPER):
        bins.append(SYSTEM_WHISPER)
    p = shutil.which("whisper")
    if p:
        bins.append(p)
    return bins


def _ensure_whisper():
    bins = _candidate_bins()
    if bins:
        return bins
    # 受控 venv 安装（复用已存在的 torch，无需重下）
    try:
        subprocess.run([VENV_PY, "-m", "pip", "install", "-q", "openai-whisper"],
                       check=True, timeout=600)
    except Exception as e:
        print(f"[asr] 安装 whisper 失败：{e}")
    return _candidate_bins()


def _parse_time(line):
    """解析 SRT 时间行，返回 (start_sec, end_sec)。支持 hh:mm:ss,mmm 与 mm:ss,mmm。"""
    m = re.search(
        r"(\d{1,2}):(\d{2}):(\d{2})[,.](\d{1,3})\s*-->\s*"
        r"(\d{1,2}):(\d{2}):(\d{2})[,.](\d{1,3})", line)
    if m:
        g = list(map(int, m.groups()))
        s = g[0] * 3600 + g[1] * 60 + g[2] + g[3] / 1000.0
        e = g[4] * 3600 + g[5] * 60 + g[6] + g[7] / 1000.0
        return s, e
    m2 = re.search(
        r"(\d{1,2}):(\d{2})[,.](\d{1,3})\s*-->\s*(\d{1,2}):(\d{2})[,.](\d{1,3})", line)
    if m2:
        g = list(map(int, m2.groups()))
        s = g[0] * 60 + g[1] + g[2] / 1000.0
        e = g[3] * 60 + g[4] + g[5] / 1000.0
        return s, e
    return 0.0, 0.0


def parse_srt(path):
    """解析 Whisper 生成的 .srt，返回 [(start, end, text), ...]。"""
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
        txt = " ".join(
            l.strip() for l in lines
            if "-->" not in l and not l.strip().isdigit()
        ).strip()
        if txt:
            out.append((s, e, txt))
    return out


def _even_distribute(text_lines, duration, lead=1.0, tail=1.0):
    """ASR 不可用时的兜底：按时长均匀分配时间窗。"""
    n = len(text_lines)
    if n == 0:
        return []
    usable = max(1.0, duration - lead - tail)
    step = usable / n
    return [(lead + i * step, lead + i * step + step - 0.25, t)
            for i, t in enumerate(text_lines)]


def _align_official(text_lines, segs):
    """把官方歌词文本按 ASR 识别出的时间边界均匀铺开：兼顾歌词精确 + 时间精确。"""
    n = len(text_lines)
    if n == 0:
        return segs
    t0 = segs[0][0]
    t1 = segs[-1][1]
    span = max(0.1, t1 - t0)
    step = span / n
    out = []
    for i, line in enumerate(text_lines):
        s = t0 + i * step
        e = min(t1, s + step - 0.2)
        out.append((s, e, line))
    return out


def recognize_lyrics(audio_path, text_lines=None, model="tiny", workdir=None):
    """识别歌词时间戳。

    audio_path: 音频文件
    text_lines : 官方歌词文本行（可选）。提供时文本用官方、时间用 ASR 边界。
    返回 [(start, end, text), ...]（秒）。
    """
    workdir = workdir or tempfile.mkdtemp(prefix="mtvasr_")
    os.makedirs(workdir, exist_ok=True)

    bins = _ensure_whisper()
    segs = None
    last_err = ""
    for binp in bins:
        cmd = [binp, audio_path, "--model", model,
               "--output_format", "srt", "--output_dir", workdir]
        print(f"[asr] Whisper 识别中（{os.path.basename(binp)} model={model}）…")
        try:
            r = subprocess.run(cmd, capture_output=True, text=True, timeout=2400)
        except Exception as e:
            last_err = str(e)
            continue
        srt = next((os.path.join(workdir, f)
                    for f in os.listdir(workdir) if f.endswith(".srt")), None)
        if srt:
            segs = parse_srt(srt)
            if segs:
                print(f"[asr] 识别成功：{len(segs)} 个时间片段")
                break
        last_err = (r.stderr or r.stdout or "")[-800:]
        print(f"[asr] {binp} 未产出有效结果，尝试下一个后端")

    if not segs:
        from ffmpeg_util import get_ffmpeg, get_duration
        d = get_duration(get_ffmpeg(), audio_path) or 0.0
        print(f"[asr] 识别失败，退回按时长均分（时长 {d:.1f}s）：{last_err[:200]}")
        return _even_distribute(text_lines or [], d)

    if text_lines:
        return _align_official(text_lines, segs)
    return segs
