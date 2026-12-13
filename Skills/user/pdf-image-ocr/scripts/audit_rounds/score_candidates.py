#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""轮1配套：用全书汉字/二元组/三元组频率给共识候选打分排序。
用法: python3 score_candidates.py <候选json> <底本目录> [输出txt]
"""
import sys, re, math, json
from pathlib import Path
from collections import Counter

CAND = Path(sys.argv[1])
SRC = Path(sys.argv[2])
OUT = Path(sys.argv[3]) if len(sys.argv) > 3 else Path('/tmp/scored_candidates.txt')
D = json.loads(CAND.read_text(encoding='utf-8'))
chs = [p.read_text(encoding='utf-8') for p in sorted(SRC.glob('*.txt'))]
H = ''.join(''.join(re.findall(r'[\u4e00-\u9fff]', t)) for t in chs)
cf = Counter(H)
bg = Counter(H[i:i+2] for i in range(len(H)-1))
tg = Counter(H[i:i+3] for i in range(len(H)-2))
HA = lambda s: re.fullmatch(r'[\u4e00-\u9fff]', s or '') is not None
# tesseract 系统性把"拳"认成这些字，不能反向改
BADRIGHT = set('源产学举')

out = []
for d in D:
    ctx = d['ctx']; i = 6
    if len(ctx) <= i + 1:
        continue
    a, w, b = ctx[i-1], d['wrong'], ctx[i+1]
    if d['right'] in BADRIGHT or not (HA(a) and HA(w) and HA(b)):
        continue
    cur = math.log(bg[a+w]+1) + math.log(bg[w+b]+1) + 0.35*math.log(tg[a+w+b]+1)
    alt = math.log(bg[a+d['right']]+1) + math.log(bg[d['right']+b]+1) + 0.35*math.log(tg[a+d['right']+b]+1)
    score = alt - cur
    if score > 0.8 and cf[d['right']] >= cf[w]*0.3:
        out.append((score, d))
out.sort(reverse=True, key=lambda x: x[0])
with OUT.open('w', encoding='utf-8') as f:
    for s, d in out:
        f.write(f"{s:6.2f} {d['chap']} p{d['page']:03d} {d['wrong']}->{d['right']}  {d['ctx']}\n")
print('scored', len(out), '输出:', OUT, '→ 高分者逐页回原图裁决')
