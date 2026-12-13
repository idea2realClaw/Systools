#!/usr/bin/env python3
"""
epub_extract.py — EPUB 纯文本提取（book-downloader v5.1）

把 EPUB（尤其是 archive.org 那种每页一个 HTML 的扫描转文本版）
提取为干净的英文 txt，去除 "Page N" 标记、OCR 噪声、多余空白。

用法:
    python3 epub_extract.py book.epub -o book_en.txt
    python3 epub_extract.py book.epub -o book_en.txt --start 1 --end 50
"""
import argparse
import glob
import html
import os
import re
import sys
import zipfile


def clean_html(raw: str) -> str:
    """从 HTML 片段抽取可读文本。"""
    s = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", raw,
               flags=re.IGNORECASE | re.DOTALL)
    s = re.sub(r"<[^>]+>", " ", s)
    s = html.unescape(s)
    s = s.replace("\u00a0", " ").replace("\u200b", "")
    s = re.sub(r"[ \t]+", " ", s)
    s = re.sub(r"\n{3,}", "\n\n", s)
    return s.strip()


def page_num(name: str):
    m = re.search(r"page_(\d+)", name)
    return int(m.group(1)) if m else None


def extract(epub_path: str, start: int = 0, end: int = 0) -> str:
    out_lines = []
    with zipfile.ZipFile(epub_path) as z:
        names = [n for n in z.namelist()
                 if re.search(r"\.(html|xhtml|htm)$", n, re.IGNORECASE)]
        # 按 page_N 页码排序，无页码的排在后面
        names.sort(key=lambda n: (page_num(n) is None, page_num(n) or 0, n))

        for name in names:
            pn = page_num(name)
            if pn is not None and start and pn < start:
                continue
            if pn is not None and end and pn > end:
                continue
            raw = z.read(name).decode("utf-8", errors="replace")
            text = clean_html(raw)
            # 去掉开头的 "Page N"
            text = re.sub(r"^Page\s+\d+\s*", "", text)
            # 去掉明显的 OCR 垃圾行（全是符号、数字、单字符）
            lines = []
            for line in text.split("\n"):
                line = line.strip()
                if not line:
                    continue
                letters = sum(c.isalpha() for c in line)
                if letters == 0 or (letters < 3 and len(line) < 8):
                    continue
                lines.append(line)
            if lines:
                out_lines.append("\n".join(lines))

    return "\n\n".join(out_lines)


def main():
    ap = argparse.ArgumentParser(description="EPUB 纯文本提取")
    ap.add_argument("epub", help="EPUB 文件路径")
    ap.add_argument("-o", "--output", help="输出 txt 路径（默认同名.txt）")
    ap.add_argument("--start", type=int, default=0, help="起始页码")
    ap.add_argument("--end", type=int, default=0, help="结束页码")
    args = ap.parse_args()

    out = args.output or os.path.splitext(args.epub)[0] + ".txt"
    text = extract(args.epub, args.start, args.end)
    with open(out, "w", encoding="utf-8") as f:
        f.write(text)
    chars = len(text)
    print(f"✅ 提取完成: {out}")
    print(f"   字符数: {chars:,} | 预估分段(1200字/段): {chars // 1200 + 1}")


if __name__ == "__main__":
    main()
