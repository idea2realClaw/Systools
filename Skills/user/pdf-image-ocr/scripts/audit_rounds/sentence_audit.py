#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""轮4：句级通顺 + 标点结构审计。
扫描书名号被 OCR 成圆括号/问号、配对异常、噪声符号、半截句。
用法: python3 sentence_audit.py <底本目录> [输出txt]
底本目录里放 01.txt 02.txt ... 各章精校稿。
"""
import sys, re
from pathlib import Path
from collections import Counter

SRC = Path(sys.argv[1]) if len(sys.argv) > 1 else Path('/tmp/tq_punct_final')
OUT = Path(sys.argv[2]) if len(sys.argv) > 2 else Path('/tmp/sentence_audit.txt')
texts = {p.stem: p.read_text(encoding='utf-8') for p in sorted(SRC.glob('*.txt'))}

PAIRS = [('“','”'), ('‘','’'), ('《','》'), ('（','）'), ('「','」'), ('【','】')]
TAIL_BAD = set('的了着和与在把被从对为以而则及或但故即亦又很太更最均皆各其之乎者也焉哉')
DOUBLE = ['的的','了了','着着','是是','在在','把把','被被','从从','对对','和和','与与','而而','则则','又又','也也','均均','皆皆','者者','之之','焉焉','乎乎','地地','得得','所所','其其','有有','不不','无无','于于','以以','为为','如如']
NOISE = re.compile(r'[A-Za-z]{2,}|[<>{}]{2,}|[=]{2,}|[_]{2,}|[~]{2,}|[?]{2,}|[·]{3,}')
NUM_BAD = re.compile(r'[0-9０-９一二三四五六七八九十百千两几]\s*(?:第|式式|年年岁|人人个|处处)')
# 书名号被 OCR 成 （X》 / 《X） / 《X？ —— 高价值信号
BOOK_BROKEN = re.compile(r'[（《][^》）\n]{1,24}[》）？]')

flags = []
for c, t in texts.items():
    for a, b in PAIRS:  # 章级配对
        na, nb = t.count(a), t.count(b)
        if na != nb:
            flags.append((c, 0, f'章级配对 {a}{b} 不等 {na}/{nb}', ''))
    for ln, line in enumerate(t.splitlines(), 1):
        s = line.strip()
        if not s:
            continue
        for a, b in [('《','》'), ('（','）')]:  # 行内配对
            if s.count(a) != s.count(b):
                flags.append((c, ln, f'行内配对 {a}{b} {s.count(a)}/{s.count(b)}', s[:120]))
        for d in DOUBLE:
            if d in s:
                flags.append((c, ln, f'连用 {d}', s[:120]))
        if NOISE.search(s):
            flags.append((c, ln, '噪声符号/拉丁', s[:120]))
        if NUM_BAD.search(s):
            flags.append((c, ln, '数字量词异常', s[:120]))
        if BOOK_BROKEN.search(s):
            flags.append((c, ln, '书名号疑似损坏', s[:120]))
        for p in re.split(r'[。！？；：，、]', s):  # 分句尾虚词（多为文言正常，人工甄别）
            p = p.strip()
            if len(p) >= 2 and p[-1] in TAIL_BAD:
                flags.append((c, ln, f'分句尾虚词「{p[-1]}」', p[:80]))

out = [f'{c} 行{ln:03d} [{kind}] {s}\n' for c, ln, kind, s in flags]
OUT.write_text(''.join(out), encoding='utf-8')
print('flags', len(flags))
print('按类型', Counter(k for _, _, k, _ in flags).most_common(20))
print('按章', Counter(c for c, _, _, _ in flags).most_common())
print('输出:', OUT)
