---
name: pdf-image-ocr
description: This skill should be used when a user wants to find PDFs that are scanned/image-only (no text layer) and turn them into searchable .txt (or other text) files via OCR. Triggers: "OCR 这些 PDF"、"把扫描版 PDF 转成文字"、"提取图片 PDF 的文本"、"检查哪些 PDF 是纯图片". Covers image-only detection (pdftotext), portable tesseract setup without admin rights, Chinese horizontal/vertical orientation handling, and a multiprocessing pipeline tuned for poster-sized scans.
---

# PDF Image-Only OCR Pipeline

Turn scanned / image-only PDFs (no embedded text layer) into `.txt` files next to the source, using a portable, no-admin toolchain and a parallelized OCR pipeline that handles Chinese horizontal **and** vertical (竖排) text.

## When to use
- User has a folder of PDFs and wants the scanned ones OCR'd to text.
- User asks to *detect* which PDFs are pure images vs. which already have a text layer.
- User wants Chinese books recognized, including traditional vertical-layout (竖排) scans.

## Toolchain (no administrator / no system poppler)
1. **Detect image-only PDFs** with `pdftotext` (ships inside WorkBuddy's bundled PortableGit:
   `.../vendor/PortableGit/mingw64/bin/pdftotext.exe`). Fast: a PDF with `< 100` extracted chars is treated as image-only. Avoid `pypdf.extract_text` — it hangs on large scanned PDFs.
2. **Portable tesseract** (no installer / no elevation):
   - Download the official UB Mannheim `tesseract-ocr-w64-setup.exe` via `urllib.request` (curl often can't write to some temp dirs in the sandbox).
   - Extract with 7-Zip: `"C:\Program Files\7-Zip\7z.exe" x setup.exe -o<outdir>` — yields `tesseract.exe` + DLLs + `tessdata/` without admin.
   - Add languages: download `chi_sim.traineddata`, `chi_sim_vert.traineddata` (plus `eng`, `osd`) into `tessdata/`. Verify with `tesseract.exe --list-langs`.
   - `winget install tesseract` does NOT work ("找不到与输入条件匹配的程序包").
3. **Render**: `pip install pypdfium2 pillow` (use the managed Python; it has no `venv` module — install directly, do not use `pip install -g`). `pypdfium2` renders without needing system poppler.

## Orientation handling (important for Chinese)
Many Chinese books are 竖排 (vertical). Run BOTH `chi_sim+eng` and `chi_sim_vert+eng` on the **first page** of each PDF, pick the one with more Han characters, and use that orientation for the **whole book** (cheap, and books are internally consistent). Per-page double-OCR is wasteful and slow.

## Performance — the critical pitfall
Do **NOT** render at a fixed `scale = 300/72`. Poster-sized scans (e.g. a page whose PDF media box is ~1632×2400 points) render to **6809×10000 px**, then you downscale — the giant intermediate bitmap dominates runtime and memory. Instead compute the scale from the page's own point size so the output's longest side is already ≤ `MAX_SIDE`:
```python
w, h = page.get_size()                      # PDF points (1/72 inch)
scale = min(DPI/72.0, MAX_SIDE / max(w, h))
bmp = page.render(scale=scale)              # output already <= MAX_SIDE
```
`MAX_SIDE ≈ 2400` is a good balance for OCR quality vs. speed on poor scans; `2400` also keeps tesseract fast.

## Parallelism
Use `concurrent.futures.ProcessPoolExecutor` (workers ≈ `min(CPU_count-2, 10)`, e.g. 10 on a 12-core box). The subprocess (tesseract) releases the GIL, so scaling is near-linear. With ~12k pages this cuts a 3-hour serial run to ~30–45 min. Each worker does `render_ocr(pdf, page, langs)`; the main process only detects orientation and writes the final `.txt` (write per-book, not per-page, so partial files don't appear mid-run).

## Reusable script
`scripts/ocr_image_pdfs.py` implements the full pipeline (detection-from-CSV or auto-detect via pdftotext, orientation pick, multiprocessing, per-page-size render, resume). Run:
```bash
python ocr_image_pdfs.py --root D:/books \
    --tess-dir "D:/books/.ocr_tmp/tesseract_portable" \
    --csv image_only_pdfs.csv --max-side 2400 --workers 10
```
If `--csv` is omitted it auto-detects image-only PDFs under `--root` using `--pdftotext <pdftotext.exe>`.

## Gotchas
- Bash `sleep` longer than ~120s gets killed by the tool timeout — don't poll with long sleeps; run OCR as a background task and wait for the completion notification.
- `cd /d` is cmd.exe syntax, not bash — use `cd "D:/path"` in git bash.
- PowerShell cannot be invoked from Bash in this sandbox; use the dedicated PowerShell tool if needed.
- Skip macOS `._` resource-fork files when walking directories.
