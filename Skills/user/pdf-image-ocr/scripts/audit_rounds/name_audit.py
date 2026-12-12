#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""轮3：专名/术语一致性聚类。
找"高频词只差一个字的低频变体"——抓 OCR 把人名/术语认成同音近形字、
且三重共识查不出（两处错成同一个字）的异写。n-gram 噪声大，只作候选池，必须回原图裁决。
用法: python3 name_audit.py <底本目录> [输出前缀]
"""
import sys, re, json
from pathlib import Path
from collections import Counter, defaultdict

SRC = Path(sys.argv[1]) if len(sys.argv) > 1 else Path('/tmp/tq_punct_final')
OUTPRE = Path(sys.argv[2]) if len(sys.argv) > 2 else Path('/tmp/name_audit')
texts = {p.stem: p.read_text(encoding='utf-8') for p in sorted(SRC.glob('*.txt'))}
HAN = lambda s: ''.join(re.findall(r'[\u4e00-\u9fff]', s))

# 书名号内容
books = Counter(); book_ctx = defaultdict(list)
# 第X式 动作名
forms = defaultdict(list)
for c, t in texts.items():
    for m in re.finditer(r'《([^》]{1,20})》', t):
        b = HAN(m.group(1))
        if 1 <= len(b) <= 12:
            books[b] += 1
            if len(book_ctx[b]) < 4:
                book_ctx[b].append((c, t[max(0,m.start()-20):m.end()+20].replace('\n','')))
    for m in re.finditer(r'第([一二三四五六七八九十百零〇]{1,6})式[\s\u3000]*([^\n。；：，]{1,18})', t):
        nm = HAN(m.group(2))[:12]
        if nm:
            forms[nm].append((c, m.group(1)))

def keys(g):
    return [(g[:i] + '*' + g[i+1:], i, g[i]) for i in range(len(g))]

grams = Counter(); gctx = defaultdict(list)
for c, t in texts.items():
    h = HAN(t)
    for n in (3, 4):
        for i in range(len(h)-n+1):
            g = h[i:i+n]
            grams[g] += 1
            if len(gctx[g]) < 2:
                gctx[g].append(c)

high = {g: n for g, n in grams.items() if n >= 6}
idx = defaultdict(list)
for g, n in high.items():
    for k, i, ch in keys(g):
        idx[k].append((g, i, ch, n))

results = []
for g, n in grams.items():
    if n > 3 or len(g) not in (3, 4):
        continue
    seen = set(); uniq = []
    for k, i, ch in keys(g):
        for hg, hi, hch, hn in idx.get(k, []):
            if hi != i or hch == ch or hn < n * 3:
                continue
            key = (hg, ch)
            if key in seen:
                continue
            seen.add(key); uniq.append((hg, hch, ch, hn))
    if uniq:
        uniq.sort(key=lambda x: -x[3])
        results.append({'low': g, 'lowfreq': n, 'cands': uniq[:6], 'ctx': gctx.get(g, [])[:2]})

out = ['===== 低频书名（可能是书名号损坏或异写）=====\n']
for b, n in sorted(books.items()):
    if n <= 2:
        out.append(f'{b}({n}) ctx={book_ctx[b][:2]}\n')
out.append('\n===== 重复/近似式名 =====\n')
for nm, v in sorted(forms.items()):
    if len(v) > 1:
        out.append(f'重复 {nm} {v}\n')
fkeys = defaultdict(list)
for nm in forms:
    for k, i, ch in keys(nm):
        fkeys[k].append((nm, i, ch))
seenpair = set()
for k, arr in fkeys.items():
    for a in arr:
        for b in arr:
            if a[1] != b[1] and a[0] != b[0]:
                pair = tuple(sorted([a[0], b[0]]))
                if pair not in seenpair:
                    seenpair.add(pair)
                    out.append(f'近似 {a[0]} <-> {b[0]}\n')
out.append('\n===== n-gram 单字异写（低频 vs 高频）=====\n')
for r in results:
    cs = '; '.join(f'{c[1]}->{c[0]}({c[3]})' for c in r['cands'][:4])
    out.append(f"{r['low']}({r['lowfreq']}) => {cs}\n")

Path(str(OUTPRE) + '.txt').write_text(''.join(out), encoding='utf-8')
Path(str(OUTPRE) + '.json').write_text(json.dumps(results, ensure_ascii=False), encoding='utf-8')
print('书名', len(books), '式名', len(forms), 'ngram异写组', len(results))
print('输出:', str(OUTPRE) + '.txt / .json；n-gram 噪声大，务必逐条回原图裁决')
