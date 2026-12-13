#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""按 PDF 页号把逐页 OCR 文本切成章节文件（绝不用 ^第X章 正则定位起点）。

实战教训：页眉「第一章 RARE 5」与真章首「第 一 章」同形，正则会把正文起点
定位到页眉，导致每章开头整页丢失。唯一可靠依据是人工确认的页号表。

用法：
 python split_chapters.py --pages-dir /tmp/book_ocr --out-dir /tmp/book_chapters \
     --starts 26,36,48,59 --titles 宗教家庭,少年时代,高中求索,大学生涯 \
     --book-name 涂长望传 --end-page 555
"""
import argparse, os, re, sys

BOOK = ''
HEAD_RE = None


def clean(text, pageno):
    """清理页眉页脚：纯页码、页码+书名、章名+页码、行首粘连页眉。"""
    out = []
    for line in text.split('\n'):
        line = line.strip()
        if not line:
            continue
        if re.match(r'^\d{1,3}$', line):
            continue
        if BOOK and re.match(r'^\d{1,3}\s*' + re.escape(BOOK) + r'\s*$', line):
            continue
        if re.match(r'^第[一二三四五六七八九十百]+章[^\d]{0,45}\d{1,3}\s*$', line):
            continue
        line = re.sub(r'^第[一二三四五六七八九十百]+章[^\d\n]{0,12}\d{1,3}\s*', '', line)
        if line.strip():
            out.append(line)
    return '\n'.join(out)


def main():
    global BOOK
    ap = argparse.ArgumentParser()
    ap.add_argument('--pages-dir', required=True, help='逐页 txt 目录，文件名 001.txt...')
    ap.add_argument('--out-dir', required=True)
    ap.add_argument('--starts', required=True, help='各章起始 PDF 页号，逗号分隔')
    ap.add_argument('--titles', required=True, help='各章标题，逗号分隔')
    ap.add_argument('--book-name', default='', help='页眉里的书名（用于清理页码+书名）')
    ap.add_argument('--end-page', type=int, required=True, help='正文最后一页（含）')
    a = ap.parse_args()
    BOOK = a.book_name
    starts = [int(x) for x in a.starts.split(',')]
    titles = a.titles.split(',')
    if len(starts) != len(titles):
        print('ERROR: --starts 与 --titles 数量不一致', file=sys.stderr); return 2
    os.makedirs(a.out_dir, exist_ok=True)
    bounds = starts + [a.end_page + 1]
    for i, (s, t) in enumerate(zip(starts, titles), 1):
        chunks = []
        for p in range(s, bounds[i]):
            fp = os.path.join(a.pages_dir, f'{p:03d}.txt')
            if not os.path.exists(fp):
                print(f'WARN 缺页 {fp}'); continue
            chunks.append(clean(open(fp, encoding='utf-8').read(), p))
        body = '\n\n'.join(x for x in chunks if x.strip())
        out = os.path.join(a.out_dir, f'{i:02d}.txt')
        with open(out, 'w', encoding='utf-8') as f:
            f.write(f'第{i:02d}章 {t}\n\n{body}\n')
        print(f'第{i:02d}章 {t}: PDF {s}-{bounds[i]-1} 页, {len(body)}字 -> {out}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
