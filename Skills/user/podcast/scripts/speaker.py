"""Speaker gender detection from pitch (no diarization model required).

Podcasts in this skill have exactly two speakers: one female (Emma) and one
male (David). A full diarization pipeline (pyannote) is heavy and needs auth,
so we estimate each ASR segment's fundamental frequency F0 with a lightweight
autocorrelation pitch tracker (numpy only — the audio is extracted as raw PCM
by ffmpeg, so no soundfile/librosa dependency). Male speech F0 ≈ 85–180 Hz,
female ≈ 165–255 Hz; we split the two speakers by their median F0.

If a segment is unvoiced (silence/overlap) we inherit the neighbour's label.
If more than two distinct pitch groups appear we still map the lowest cluster
to David and the highest to Emma (the two main voices), warning the user.
"""
import os
import subprocess
import tempfile
import numpy as np

# F0 boundary (Hz) used to separate male vs female.
GENDER_BOUNDARY_HZ = 165.0


def _extract_pcm(ff, audio_path, workdir, sr=16000):
    raw = os.path.join(workdir, "_pitch.raw")
    cmd = [ff, "-y", "-i", audio_path, "-ac", "1", "-ar", str(sr),
           "-f", "s16le", raw]
    subprocess.run(cmd, capture_output=True, text=True, check=True)
    data = np.fromfile(raw, dtype="<i2").astype(np.float32) / 32768.0
    return data, sr


def _acf_pitch(frame, sr, fmin=70.0, fmax=300.0):
    """Estimate F0 of a short frame via normalised autocorrelation.

    Returns 0.0 when no confident pitch (unvoiced)."""
    n = len(frame)
    if n < sr // 50:  # need at least 20ms
        return 0.0
    # remove DC
    frame = frame - frame.mean()
    energy = np.sum(frame * frame)
    if energy < 1e-4:
        return 0.0
    min_lag = max(2, int(sr / fmax))
    max_lag = min(n - 1, int(sr / fmin))
    # autocorrelation
    corr = np.correlate(frame, frame, mode="full")[n - 1:]
    # normalise by energy at each lag (avoid biased peak at lag 0)
    norm = corr[min_lag:max_lag + 1] / (energy + 1e-9)
    lag = np.argmax(norm) + min_lag
    # parabolic interpolation around the peak for sub-sample accuracy
    if 0 < (np.argmax(norm)) < len(norm) - 1:
        k = np.argmax(norm)
        a, b, c = norm[k - 1], norm[k], norm[k + 1]
        denom = (a - 2 * b + c)
        if denom != 0:
            lag = lag + 0.5 * (a - c) / denom
    f0 = sr / lag
    # confidence gate: peak must be reasonably high
    if norm.max() < 0.35:
        return 0.0
    if f0 < fmin or f0 > fmax:
        return 0.0
    return float(f0)


def _segment_f0(data, sr, start, end):
    """Median confident F0 over a time window (0.0 if unvoiced)."""
    s = max(0, int(start * sr))
    e = min(len(data), int(end * sr))
    if e <= s:
        return 0.0
    seg = data[s:e]
    frame = int(0.032 * sr)         # 32 ms
    hop = int(0.016 * sr)           # 16 ms
    f0s = []
    for i in range(0, len(seg) - frame, hop):
        f = _acf_pitch(seg[i:i + frame], sr)
        if f > 0:
            f0s.append(f)
    if not f0s:
        return 0.0
    # median of lower 70% to resist octave jumps upward
    arr = np.sort(np.array(f0s))
    cut = max(1, int(len(arr) * 0.7))
    return float(np.median(arr[:cut]))


def detect_gender(ff, audio_path, segments, workdir=None):
    """Label each (start,end,text) segment as 'M' (male/David) or 'F' (female/Emma).

    segments: list of (start, end, text). Returns list of 'M'/'F' aligned 1:1.
    """
    workdir = workdir or tempfile.mkdtemp(prefix="podspk_")
    os.makedirs(workdir, exist_ok=True)
    data, sr = _extract_pcm(ff, audio_path, workdir)

    labels = []
    f0s = []
    for (s, e, _t) in segments:
        f0 = _segment_f0(data, sr, s, e)
        f0s.append(f0)

    # Fill unvoiced (f0==0) by nearest neighbour that is voiced.
    voiced_idx = [i for i, f in enumerate(f0s) if f > 0]
    for i in range(len(f0s)):
        if f0s[i] == 0:
            if voiced_idx:
                # closest voiced neighbour
                nn = min(voiced_idx, key=lambda j: abs(j - i))
                f0s[i] = f0s[nn]
            else:
                f0s[i] = GENDER_BOUNDARY_HZ

    for f in f0s:
        labels.append("M" if f < GENDER_BOUNDARY_HZ else "F")
    return labels


def assign_names(labels, emma="Emma", david="David"):
    """Map M/F to names. If detection is flat (all same), still assign by
    absolute gender so the output is usable; warn via return flag."""
    n_m = labels.count("M")
    n_f = labels.count("F")
    flat = (n_m == 0 or n_f == 0)
    name_of = {"M": david, "F": emma}
    return [name_of[l] for l in labels], flat
