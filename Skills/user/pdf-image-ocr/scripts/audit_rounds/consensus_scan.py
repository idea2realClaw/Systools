#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""轮1：三重 OCR 共识 + 语言打分。
把每页多套 PSM 的 OCR（如 psm3/psm6/psm11）与底本对齐，取"多套一致且与底本不同"的异字候选。
用法: python3 consensus_scan.py <底本目录> <页OCR目录1> <页OCR目录2> <页OCR目录3> [页码范围JSON] [输出json]
页码范围JSON格式: {"01":[8,9],"02":[14,16],...} 值为该章 PDF 页起止（1-based）。
目录内页OCR文件名需含三位页码，如 p-001_psm3.txt / 001.txt；脚本按正则提取页码。
"""
import sys, re, json, math
from pathlib import Path
from collections import Counter
from difflib import SequenceMatcher

SRC = Path(sys.argv[1])
OCR_DIRS = [Path(x) for x in sys.argv[2:5]]
RANGE_JSON = Path(sys.argv[5]) if len(sys.argv) > 5 else None
OUT = Path(sys.argv[6]) if len(sys.argv) > 6 else Path('/tmp/consensus_candidates.json')
HAN = lambda s: ''.join(re.findall(r'[\u4e00-\u9fff]', s))

chapters = sorted(SRC.glob('*.txt'))
chap_text = {p.stem: HAN(p.read_text(encoding='utf-8')) for p in chapters}
if RANGE_JSON and RANGE_JSON.exists():
    page_range = json.loads(RANGE_JSON.read_text(encoding='utf-8'))
else:
    page_range = {}

def page_files(d):
    out = {}
    for f in d.glob('*.txt'):
        m = re.search(r'(\d{3})', f.name)
        if m:
            out[int(m.group(1))] = f
    return out

PF = [page_files(d) for d in OCR_DIRS]
allpages = sorted(set.intersection(*[set(pf) for pf in PF]))

def amap(a, b):
    """a 中每个汉字位置 -> b 中对应位置（SequenceMatcher 对齐）"""
    m = {}
    sm = SequenceMatcher(None, a, b, autojunk=False)
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == 'equal':
            for k in range(i2 - i1):
                m[i1 + k] = j1 + k
        elif tag == 'replace':
            n, mm = i2 - i1, j2 - j1
            for k in range(n):
                m[i1 + k] = j1 + k if k < mm else None
        elif tag == 'delete':
            for k in range(i2 - i1):
                m[i1 + k] = None
    return m

out = []
for p in allpages:
    texts = [HAN(pf[p].read_text(encoding='utf-8')) for pf in PF]
    if min(len(x) for x in texts) < 30:
        continue
    h0 = texts[0]
    maps = [amap(h0, h) for h in texts[1:]]
    chap = next((c for c, (s, e) in page_range.items() if s <= p <= e), None)
    if not chap:
        continue
    ct = chap_text[chap]
    for i, ch in enumerate(h0):
        js = [m.get(i) for m in maps]
        if any(j is None for j in js):
            continue
        votes = [texts[k+1][js[k]] for k in range(len(js))]
        if len(set(votes)) == 1 and votes[0] != ch:  # 多套一致且与底本不同
            ctx = h0[max(0, i-6):i+7]
            if len(ctx) >= 7 and ctx in ct:
                out.append({'chap': chap, 'page': p, 'wrong': ch,
                            'right': votes[0], 'ctx': ctx})

seen = set(); uniq = []
for d in out:
    key = (d['chap'], d['wrong'], d['right'], d['ctx'])
    if key not in seen:
        seen.add(key); uniq.append(d)
OUT.write_text(json.dumps(uniq, ensure_ascii=False, indent=1), encoding='utf-8')
print('候选', len(uniq), '按章', Counter(d['chap'] for d in uniq))
print('输出:', OUT, '→ 接 score_candidates.py 打分后回原图裁决')
