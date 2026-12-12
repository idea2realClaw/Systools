#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""macOS 扫描 PDF 整本 OCR：pdftoppm -> PIL 灰度裁边放大 -> tesseract stdin -> 逐页 txt。

要点（来自实战）：
 - macOS tesseract 直接读图片路径会失败，必须把 PNG bytes 经 stdin 传入。
 - 灰度 + 裁掉页边 + 放大 2x，差扫描识别率明显提升。
 - 断点续跑：目标页 txt 已存在且非空即跳过。
 - 多进程并行；每页独立临时文件，避免并发冲突。

用法：
 python ocr_macos_pipeline.py --pdf book.pdf --out-dir /tmp/book_ocr \
     --start 1 --end 555 --workers 4 --dpi 240 --lang chi_sim
"""
import argparse, io, os, subprocess, sys, time
from concurrent.futures import ProcessPoolExecutor, as_completed
from PIL import Image

PDF = None
OUTDIR = None
DPI = 240
LANG = 'chi_sim'
PSM = '6'


def ocr_page(p):
    out = os.path.join(OUTDIR, f'{p:03d}.txt')
    if os.path.exists(out) and os.path.getsize(out) > 100:
        return (p, 'skip')
    prefix = os.path.join(OUTDIR, f'_tmp_{p}')
    png = prefix + '.png'
    try:
        r = subprocess.run(['pdftoppm', '-f', str(p), '-l', str(p), '-r', str(DPI),
                            '-png', '-singlefile', PDF, prefix], capture_output=True)
        if r.returncode != 0 or not os.path.exists(png):
            return (p, 'render-fail: ' + (r.stderr or b'').decode('utf-8', 'replace')[-120:])
        im = Image.open(png).convert('L')
        w, h = im.size
        crop = im.crop((int(w * 0.05), int(h * 0.06), int(w * 0.96), int(h * 0.92)))
        crop = crop.resize((crop.width * 2, crop.height * 2), Image.LANCZOS)
        buf = io.BytesIO(); crop.save(buf, format='PNG')
        t = subprocess.run(['tesseract', 'stdin', 'stdout', '-l', LANG,
                            '--psm', PSM], input=buf.getvalue(), capture_output=True)
        text = t.stdout.decode('utf-8', 'replace')
        if not text.strip():
            return (p, 'empty-ocr')
        with open(out, 'w', encoding='utf-8') as f:
            f.write(text)
        return (p, f'ok {len(text)}字')
    except Exception as e:
        return (p, f'ERR {type(e).__name__}: {str(e)[:120]}')
    finally:
        try: os.remove(png)
        except OSError: pass


def init(pdf, outdir, dpi, lang, psm):
    global PDF, OUTDIR, DPI, LANG, PSM
    PDF, OUTDIR, DPI, LANG, PSM = pdf, outdir, dpi, lang, psm
    os.makedirs(OUTDIR, exist_ok=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--pdf', required=True, help='扫描版 PDF 路径')
    ap.add_argument('--out-dir', required=True, help='逐页 txt 输出目录')
    ap.add_argument('--start', type=int, default=1)
    ap.add_argument('--end', type=int, required=True)
    ap.add_argument('--workers', type=int, default=4)
    ap.add_argument('--dpi', type=int, default=240)
    ap.add_argument('--lang', default='chi_sim')
    ap.add_argument('--psm', default='6')
    a = ap.parse_args()
    init(a.pdf, a.out_dir, a.dpi, a.lang, a.psm)
    pages = list(range(a.start, a.end + 1))
    print(f'OCR {len(pages)} 页: {a.pdf} -> {a.out_dir}, workers={a.workers}, dpi={a.dpi}', flush=True)
    t0 = time.time(); done = 0; fails = []
    with ProcessPoolExecutor(max_workers=a.workers, initializer=init,
                             initargs=(a.pdf, a.out_dir, a.dpi, a.lang, a.psm)) as ex:
        futs = {ex.submit(ocr_page, p): p for p in pages}
        for f in as_completed(futs):
            p, st = f.result()
            done += 1
            if st.startswith(('render-fail', 'empty-ocr', 'ERR')):
                fails.append((p, st))
            if done % 10 == 0 or st.startswith(('render-fail', 'ERR')):
                print(f'[{done}/{len(pages)}] p{p:03d} {st} '
                      f'累计{(time.time()-t0)/60:.1f}分', flush=True)
    print(f'完成 {done}/{len(pages)}，用时 {(time.time()-t0)/60:.1f} 分，失败 {fails}', flush=True)
    return 1 if fails else 0


if __name__ == '__main__':
    sys.exit(main())
