#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
pdf-image-ocr: 将"纯图片/扫描版 PDF"（无文本层）OCR 为同目录 .txt。

特性：
 - 每本 PDF 仅在第 1 页比较 横排(chi_sim+eng) 与 竖排(chi_sim_vert+eng)，
   按汉字数择优确定全书方向，避免逐页双 OCR。
 - ProcessPoolExecutor 多进程并行（默认按 CPU 核数）。
 - 按页面实际点尺寸直接算渲染 scale，使输出最长边 <= MAX_SIDE，
   **避免先把海报级 PDF 渲染成 6809x10000 巨型位图再缩放**（关键性能坑）。
 - 断点续跑：目标 .txt 已存在则跳过。

依赖（均无需管理员）：
 - 便携 tesseract（含 chi_sim/chi_sim_vert/eng/osd）：把 tesseract.exe 所在目录作为
   TESSERACT_DIR 传入，或将其 bin 加入 PATH。
 - pip install pypdfium2 pillow

用法：
 python ocr_image_pdfs.py --root D:/books --tess-dir D:/tesseract_portable \
        --csv image_only_pdfs.csv --max-side 2400 --workers 10
 若省略 --csv，则扫描 --root 下所有 *.pdf 并自动判定纯图片（pdftotext 字符<阈值）。
"""
import os, sys, csv, argparse, subprocess, tempfile, time, unicodedata
from concurrent.futures import ProcessPoolExecutor, as_completed
import pypdfium2 as pdfium
from PIL import Image, ImageOps


def han_count(s):
    c = 0
    for ch in s:
        o = ord(ch)
        if (0x3400 <= o <= 0x4DBF) or (0x4E00 <= o <= 0x9FFF) or \
           (0xF900 <= o <= 0xFAFF) or (0x3000 <= o <= 0x303F) or \
           (0xFF00 <= o <= 0xFFEF):
            c += 1
    return c


def preprocess(pil):
    return ImageOps.autocontrast(pil.convert("L"))


def smart_resize(pil, max_side):
    w, h = pil.size
    m = max(w, h)
    if m > max_side:
        r = max_side / m
        return pil.resize((int(w * r), int(h * r)), Image.LANCZOS)
    return pil


def render_ocr(pdf_path, idx, langs, dpi, max_side, tess_exe, psm=6):
    doc = pdfium.PdfDocument(pdf_path)
    page = doc[idx]
    w, h = page.get_size()
    scale = min(dpi / 72.0, max_side / max(w, h))
    if scale <= 0:
        scale = 1
    bmp = page.render(scale=scale)
    pil = bmp.to_pil().convert("RGB")
    doc.close()
    pil = smart_resize(preprocess(pil), max_side)
    fd, png = tempfile.mkstemp(suffix=".png")
    os.close(fd)
    pil.save(png)
    fd2, out = tempfile.mkstemp(suffix=".txt")
    os.close(fd2)
    out_base = out[:-4]
    cmd = [tess_exe, png, out_base, "-l", langs, "--psm", str(psm)]
    try:
        subprocess.run(cmd, capture_output=True, timeout=120)
        with open(out, "r", encoding="utf-8", errors="ignore") as f:
            txt = f.read()
    except Exception:
        txt = ""
    finally:
        for f in (png, out):
            try: os.remove(f)
            except: pass
    return txt


def detect_langs(pdf_path, dpi, max_side, tess_exe):
    try:
        h = render_ocr(pdf_path, 0, "chi_sim+eng", dpi, max_side, tess_exe, 6)
        v = render_ocr(pdf_path, 0, "chi_sim_vert+eng", dpi, max_side, tess_exe, 6)
    except Exception:
        return "chi_sim+eng"
    return "chi_sim_vert+eng" if han_count(v) > han_count(h) else "chi_sim+eng"


def list_image_only(root, pdftotext, thresh=100):
    """用 pdftotext 快速判定纯图片 PDF（无文本层）。"""
    out = []
    for dp, _, fns in os.walk(root):
        for fn in fns:
            if not fn.lower().endswith(".pdf") or fn.startswith("._"):
                continue
            fp = os.path.join(dp, fn)
            try:
                r = subprocess.run([pdftotext, "-q", fp, "-"],
                                   capture_output=True, timeout=60)
                n = len(r.stdout.decode("utf-8", "ignore").strip())
                if n < thresh:
                    out.append(fp)
            except Exception:
                pass
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", required=True)
    ap.add_argument("--tess-dir", default=None,
                    help="便携 tesseract 目录（含 tesseract.exe 与 tessdata）")
    ap.add_argument("--csv", default=None,
                    help="可选：含 path,type(IMAGE-ONLY) 的 CSV，仅处理其中纯图片项")
    ap.add_argument("--max-side", type=int, default=2400)
    ap.add_argument("--dpi", type=int, default=300)
    ap.add_argument("--workers", type=int, default=max(1, os.cpu_count() or 4))
    ap.add_argument("--pdftotext", default=None,
                    help="pdftotext.exe 路径（用于自动判定纯图片；可留空若给定 --csv）")
    args = ap.parse_args()

    tess_exe = None
    if args.tess_dir:
        cand = os.path.join(args.tess_dir, "tesseract.exe")
        if os.path.exists(cand):
            tess_exe = cand
    if not tess_exe:
        tess_exe = "tesseract"  # 假设在 PATH

    if args.csv:
        targets = []
        with open(args.csv, encoding="utf-8-sig", newline="") as f:
            for r in csv.DictReader(f):
                if r.get("type") == "IMAGE-ONLY":
                    targets.append(os.path.join(args.root, r["path"]))
    else:
        assert args.pdftotext, "需提供 --pdftotext 或 --csv"
        targets = list_image_only(args.root, args.pdftotext)

    print(f"[INFO] 待 OCR: {len(targets)} 本，workers={args.workers}, max_side={args.max_side}", flush=True)

    with ProcessPoolExecutor(max_workers=args.workers) as ex:
        for i, full in enumerate(targets, 1):
            out_txt = os.path.splitext(full)[0] + ".txt"
            base = os.path.basename(full)
            if os.path.exists(out_txt):
                print(f"[{i}/{len(targets)}] 跳过(已存在): {base}", flush=True)
                continue
            try:
                doc = pdfium.PdfDocument(full)
                n = len(doc)
                doc.close()
            except Exception:
                print(f"[{i}/{len(targets)}] 打不开: {base}", flush=True)
                continue
            t0 = time.time()
            langs = detect_langs(full, args.dpi, args.max_side, tess_exe)
            orient = "竖排" if "vert" in langs else "横排"
            texts = [None] * n
            fut = {ex.submit(render_ocr, full, p, langs, args.dpi, args.max_side, tess_exe, 6): p
                   for p in range(n)}
            for f in as_completed(fut):
                p = fut[f]
                try:
                    texts[p] = f.result()
                except Exception:
                    texts[p] = ""
            lines = [f"\n\n===== 第 {p+1} 页 =====\n\n{(texts[p] or '').strip()}"
                     for p in range(n)]
            with open(out_txt, "w", encoding="utf-8") as f:
                f.write(f"# OCR 文本来源：{base}\n# 共 {n} 页，识别方向：{orient}\n")
                f.write("".join(lines))
            print(f"[{i}/{len(targets)}] 完成 方向={orient} 页={n} 用时{int(time.time()-t0)}s {base}", flush=True)
    print("[DONE]", flush=True)


if __name__ == "__main__":
    main()
