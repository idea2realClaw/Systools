#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""轮2：段落级覆盖审计。
正文按自然段切分，逐段在三套页 OCR 里做 shingles 覆盖评分，覆盖分低的段落 =
整句错/整段乱码/图注混入正文/漏句。这是唯一能抓"整段级"漏改的查法。
表格/标题/诗歌天然低分是假阳性，需人工甄别。
用法: python3 para_audit.py <底本目录> <页OCR目录1> <页OCR目录2> <页OCR目录3> [输出json]
三套 OCR 目录内页文件名需含三位页码；每章章节归属按文件 stem 排序对应。
"""
import sys, re, json
from pathlib import Path
from collections import defaultdict

SRC = Path(sys.argv[1])
OCR_DIRS = [Path(x) for x in sys.argv[2:5]]
OUT = Path(sys.argv[5]) if len(sys.argv) > 5 else Path('/tmp/para_low.json')
HAN = lambda s: ''.join(re.findall(r'[\u4e00-\u9fff]', s))
K = 5  # shingles 长度

def page_ocr(d):
    """返回 {页码: 三套合并的汉字串}"""
    pages = defaultdict(list)
    for f in sorted(d.glob('*.txt')):
        m = re.search(r'(\d{3})', f.name)
        if m:
            pages[int(m.group(1))].append(HAN(f.read_text(encoding='utf-8')))
    return pages

PO = [page_ocr(d) for d in OCR_DIRS]
allpages = sorted(set.intersection(*[set(p) for p in PO]))

def shingles(h):
    return set(h[i:i+K] for i in range(len(h)-K+1))

# 每页每套 OCR 的 shingle 集
page_sh = {}
for p in allpages:
    page_sh[p] = [shingles(''.join(PO[k][p])) if PO[k].get(p) else set() for k in range(3)]

results = []
for pf in sorted(SRC.glob('*.txt')):
    chap = pf.stem
    for ln, line in enumerate(pf.read_text(encoding='utf-8').splitlines(), 1):
        h = HAN(line)
        if len(h) < 12:
            continue
        sh = shingles(h)
        if not sh:
            continue
        cov = {}
        for p in allpages:
            best = max((len(sh & s) / len(sh) for s in page_sh[p]), default=0)
            if best >= 0.25:
                cov[p] = round(best, 2)
        low = min(cov.values()) if cov else 0.0
        results.append({'chap': chap, 'line': ln, 'raw': line[:300],
                        'cov': cov, 'low': round(low, 2),
                        'best_page': max(cov, key=cov.get) if cov else None})

results.sort(key=lambda d: d['low'])
OUT.write_text(json.dumps(results, ensure_ascii=False, indent=1), encoding='utf-8')
print('段落', len(results), '低覆盖(<0.5)段落', sum(1 for d in results if d['low'] < 0.5))
print('输出:', OUT, '→ 低分段落逐条回原图裁决（表格/标题/诗歌为假阳性）')
