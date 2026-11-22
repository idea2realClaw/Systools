#!/usr/bin/env python3
"""Podcast 逐句校对工具（每句校对 workhorse）。

为什么需要它
------------
faster-whisper 的 ASR 常有同音/形近错字（科为→柯维、生贯物→生万物、
硬设→映射、钥匙第一→要事第一……）。两步走流程里，WorkBuddy（或人工）
校对后，需要把"正确的句子"按原来的时间戳对齐回去，再交给
`generate_podcast.py --proofread-json` 出成片。这个脚本就是做"对齐"这一步，
避免把上百句逐一手敲进 JSON。

工作流
------
1. 先出草稿，拿到带时间戳 + 说话人前缀的 SRT：
       python scripts/generate_podcast.py --audio ep.mp3 --draft
   （草稿在系统临时目录的 draft.srt，路径会打印出来）
2. 把 draft.srt 的每一句，对照真实文稿/原意逐句改对，写进一个纯文本文件
   `proof.txt` —— **每行一句，顺序与 draft.srt 的段落一一对应**。
   说话人标签（Emma:/David:）沿用草稿里已有的；若某一行你自己在开头写了
   "Emma:" / "David:"，就以你写的为准。
3. 对齐并生成 proofread JSON：
       python scripts/proofread.py build \
           --draft draft.srt --proof proof.txt \
           --shift 4 --out proofread.json
   （--shift 4 表示音频已裁掉前 4 秒，这里把时间戳整体前移 4s 并丢掉的片段）
4. 出最终成片：
       python scripts/generate_podcast.py --audio ep_trim.mp3 \
           --proofread-json proofread.json --width 720 --height 720 \
           --out ep_podcast.mp4

proofread.json 格式（generate_podcast 可直接消费）：
   {"segments":[{"start":0.98,"end":3.94,"speaker":"Emma","text":"…"}, …]}
"""
import argparse
import json
import os
import re
import sys

_SPK = re.compile(r"^\s*(Emma|David)\s*[：:]\s*")
_TIME = re.compile(
    r"(\d{1,2}):(\d{2}):(\d{2})[,.](\d{1,3})\s*-->\s*"
    r"(\d{1,2}):(\d{2}):(\d{2})[,.](\d{1,3})")


def _frac_sec(fs):
    """SRT 小数位 1..3 都表示同一量级：'3'→0.3s '30'→0.30s '300'→0.300s。"""
    n = int(fs)
    return n / (10 ** len(fs))


def parse_draft_srt(path):
    """解析草稿 SRT -> [{'start','end','speaker','text'}]。"""
    with open(path, encoding="utf-8", errors="ignore") as f:
        raw = f.read()
    out = []
    for block in re.split(r"\n\s*\n", raw.strip()):
        lines = [l for l in block.strip().splitlines() if l.strip()]
        if len(lines) < 2:
            continue
        tm = next((l for l in lines if "-->" in l), None)
        if not tm:
            continue
        m = _TIME.search(tm)
        if not m:
            continue
        h1, m1, s1, f1, h2, m2, s2, f2 = m.groups()
        start = int(h1) * 3600 + int(m1) * 60 + int(s1) + _frac_sec(f1)
        end = int(h2) * 3600 + int(m2) * 60 + int(s2) + _frac_sec(f2)
        text = " ".join(
            l.strip() for l in lines
            if "-->" not in l and not l.strip().isdigit()
        ).strip()
        sp = ""
        mm = _SPK.match(text)
        if mm:
            sp = mm.group(1)
            text = text[mm.end():].strip()
        out.append({"start": start, "end": end, "speaker": sp, "text": text})
    return out


def load_proof_lines(path):
    with open(path, encoding="utf-8", errors="ignore") as f:
        return [l.rstrip("\n") for l in f.read().splitlines()]


def build(draft_path, proof_path, out_path, shift=0.0):
    segs = parse_draft_srt(draft_path)
    proofs = load_proof_lines(proof_path)
    if not segs:
        print("[proofread] draft.srt 解析为空，请检查路径")
        sys.exit(1)

    out = []
    n_proof = len(proofs)
    for i, seg in enumerate(segs):
        text = seg["text"]
        sp = seg["speaker"]
        # 第 i 句若有对应校对行，且非空，则替换文本（speaker 可被该行覆盖）
        if i < n_proof and proofs[i].strip():
            line = proofs[i].strip()
            mm = _SPK.match(line)
            if mm:
                sp = mm.group(1)
                line = line[mm.end():].strip()
            text = line
        s = max(0.0, seg["start"] - shift)
        e = seg["end"] - shift
        if e <= 0.01:
            continue  # 落在被裁剪区间内的片段直接丢弃
        out.append({
            "start": round(s, 2),
            "end": round(e, 2),
            "speaker": sp,
            "text": text,
        })

    with open(out_path, "w", encoding="utf-8") as f:
        json.dump({"segments": out}, f, ensure_ascii=False, indent=1)

    print(f"[proofread] 草稿 {len(segs)} 段，校对稿 {n_proof} 行")
    if n_proof != len(segs):
        used = min(n_proof, len(segs))
        print(f"[proofread] 注意：校对行数({n_proof})与草稿段数({len(segs)})不一致，"
              f"仅前 {used} 段被替换，其余保留原 ASR 文本。")
    print(f"[proofread] 已写出 {len(out)} 段 -> {out_path}")
    if shift:
        print(f"[proofread] 时间戳已整体前移 {shift}s（对齐裁剪后的音频）")


def main():
    ap = argparse.ArgumentParser(description="Podcast 逐句校对对齐工具")
    sub = ap.add_subparsers(dest="cmd", required=True)

    b = sub.add_parser("build", help="把校对稿对齐回草稿的时间戳")
    b.add_argument("--draft", required=True,
                   help="generate_podcast --draft 产出的 draft.srt")
    b.add_argument("--proof", required=True,
                   help="校对稿 .txt：每行一句，顺序与草稿段落一一对应")
    b.add_argument("--out", required=True, help="输出 proofread.json")
    b.add_argument("--shift", type=float, default=0.0,
                   help="时间戳整体前移秒数（音频已裁掉前 N 秒时用，默认 0）")
    args = ap.parse_args()

    if args.cmd == "build":
        build(args.draft, args.proof, args.out, args.shift)


if __name__ == "__main__":
    main()
