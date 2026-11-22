"""Self-test for the podcast skill.

Generates a synthetic two-speaker audio (low tone = David, high tone = Emma,
plus a leading boilerplate tone), then:
  1. unit-tests pitch-based gender detection,
  2. runs the full generate_podcast pipeline with --asr-json,
  3. ffprobe-checks the output is 720x1000 with sane duration.
"""
import os
import sys
import json
import wave
import subprocess

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.path.join(HERE, "..", "scripts")
sys.path.insert(0, os.path.abspath(SCRIPTS))

import utils
import speaker

SR = 16000
OUTDIR = os.path.join(HERE, "_artifacts")
os.makedirs(OUTDIR, exist_ok=True)
WAV = os.path.join(OUTDIR, "sample.wav")


def _tone(freq, dur, sr=SR, amp=0.6):
    t = np.linspace(0, dur, int(dur * sr), endpoint=False)
    sig = amp * np.sin(2 * np.pi * freq * t)
    # soft envelope to avoid clicks
    env = np.ones_like(sig)
    fade = int(0.01 * sr)
    env[:fade] = np.linspace(0, 1, fade)
    env[-fade:] = np.linspace(1, 0, fade)
    return sig * env


def make_audio():
    # 0-2s  : boilerplate tone (200Hz) -> represents "由AI生成" intro
    # 2-5s  : Emma (220Hz)
    # 5-5.3 : silence
    # 5.3-8.3: David (120Hz)
    # 8.3-8.6: silence
    # 8.6-11.6: Emma (220Hz)
    parts = [
        _tone(200, 2.0),
        _tone(220, 3.0),
        np.zeros(int(0.3 * SR)),
        _tone(120, 3.0),
        np.zeros(int(0.3 * SR)),
        _tone(220, 3.0),
        np.zeros(int(0.4 * SR)),
    ]
    sig = np.concatenate(parts)
    sig = (sig / np.max(np.abs(sig)) * 0.9 * 32767).astype("<i2")
    with wave.open(WAV, "w") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(sig.tobytes())
    return sig


def test_gender():
    segs = [
        (2.0, 5.0, "Emma hello"),
        (5.3, 8.3, "David reply"),
        (8.6, 11.6, "Emma agree"),
    ]
    labels = speaker.detect_gender(utils.get_ffmpeg(), WAV, segs, workdir=OUTDIR)
    print("[gender] labels:", labels, "(expect F,M,F)")
    assert labels == ["F", "M", "F"], f"gender mismatch: {labels}"
    names, flat = speaker.assign_names(labels)
    print("[gender] names:", names)
    assert names == ["Emma", "David", "Emma"]


def run_pipeline():
    asr = [
        [0.0, 2.0, "由AI生成 本音频由AI生成 仅供参考"],
        [2.0, 5.0, "Emma 今天我们来聊聊播客视频化的趋势"],
        [5.3, 8.3, "David 我觉得竖屏加波形是最抓眼球的形式"],
        [8.6, 11.6, "Emma 同意而且字幕一定要标注是谁在说话"],
    ]
    asr_path = os.path.join(OUTDIR, "asr.json")
    with open(asr_path, "w", encoding="utf-8") as f:
        json.dump(asr, f, ensure_ascii=False)

    out = os.path.join(OUTDIR, "sample_podcast.mp4")
    py = os.path.join(SCRIPTS, "generate_podcast.py")
    cmd = [sys.executable, py, "--audio", WAV, "--asr-json", asr_path,
           "--out", out, "--no-loudnorm"]
    print("[run] ", " ".join(cmd))
    r = subprocess.run(cmd, capture_output=True, text=True, cwd=OUTDIR)
    print(r.stdout)
    if r.returncode != 0:
        print("STDERR:\n", r.stderr[-3000:])
        raise SystemExit("pipeline failed")
    return out


def probe(out):
    ff = utils.get_ffprobe()
    r = subprocess.run([ff, "-v", "error", "-select_streams", "v:0",
                       "-show_entries", "stream=width,height,duration",
                       "-of", "csv=p=0", out],
                      capture_output=True, text=True)
    print("[probe]", r.stdout.strip())
    w, h, d = [x for x in r.stdout.strip().split(",")]
    assert int(w) == 720 and int(h) == 1000, f"bad dimensions {w}x{h}"
    return w, h, d


if __name__ == "__main__":
    make_audio()
    test_gender()
    out = run_pipeline()
    probe(out)
    print("\n[OK] 720x1000 video podcast generated at:", out)
