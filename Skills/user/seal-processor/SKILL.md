---
name: seal-processor
description: This skill should be used when the user needs to automatically detect and crop a red seal/stamp from a photo. It follows the "Shuizhu version" grayscale projection method adopted by the master on 2026-08-12.
agent_created: true
---

# Seal Processor

## Overview

Automatically detect the bounding box of a seal/stamp in an image and crop it with a fixed padding, using the grayscale projection + derivative + Gaussian smoothing method corrected by the master.

Trigger this skill when:
- The user sends a seal/stamp image and asks to extract/crop/split it.
- The user refers to "印章处理", "分割印章", "按水珠版流程", or similar.
- The user needs the seal boundaries corrected (left boundary −10 px, bottom boundary +10 px) and cropped with ±15 px padding.

## Standard Workflow

1. Locate the seal via the **red channel** first (the seal is red; skin/hand is pinkish, so plain grayscale confuses them):
   - Build a high-saturation red mask: keep pixels where `R > 150 and (R-G) > 120 and (R-B) > 120`. This isolates the bright-red seal body from skin.
   - The seal bounding box = min/max x and y of mask pixels. This box is stable across Δ thresholds 90–120.
   - Cross-check with the red-channel column-sum derivative peaks (left/right). Use the mask box as the primary boundary.
2. Apply master correction:
   - `left = left_raw - 10` (move left)
   - `bottom = bottom_raw + 10` (move down)
3. Crop with ±15 px padding:
   - `crop_box = (left - 15, top - 15, right + 15, bottom + 15)`
4. Save outputs: red-channel grayscale, red mask, marked image (red=mask box, blue=red-channel column peaks, green=final crop box), cropped seal, and a text report.

> **Pitfall (龙火儿 2026-08-12):** Do NOT use plain grayscale projection to find boundaries. Grayscale catches finger/skin edges and shifts the box by ~150 px. Always isolate the red seal with the red channel/mask first.

## How to Use

Run the bundled script directly:

```bash
python ~/.workbuddy/skills/seal-processor/scripts/process_seal.py <input_image> [output_dir]
```

If `output_dir` is omitted, results are written to `./seal_output/`.

The script is pure-PIL (no numpy/scipy required) so it works in minimal Python environments.

## Output Files

For an input named `seal.jpg`, the script produces:

- `seal_gray.jpg` — grayscale version
- `seal_marked.jpg` — original image with red boundary lines and blue crop box
- `seal_cropped.jpg` — final cropped seal
- `seal_report.txt` — original size, raw/corrected boundaries, and crop box

## Important Corrections

- Do **not** flip the master correction: left boundary is `−10`, bottom boundary is `+10`.
- If the result still looks slightly off, compare with the marked image and adjust the raw peak detection ROI or the correction offsets as instructed by the master.
