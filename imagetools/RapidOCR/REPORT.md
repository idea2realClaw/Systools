# RapidOCR PP-OCRv6 NPU Conversion Report

## Overview

| Item | Value |
|------|-------|
| Models | PP-OCRv6 det / cls / rec (RapidOCR) |
| Precision | FP16 |
| DLC type | Cross-platform (HTP v73 + v81) |
| Target | Windows on Snapdragon (WoS) ARM64, HTP v73 |
| QAIRT SDK | 2.48.40.260702 |
| Date | 2026-07-21 |

## Conversion Summary

| Model | Input Shape | Output Shape | DLC | Context Binary | Notes |
|-------|-------------|--------------|-----|----------------|-------|
| ppocrv6_det | [1, 3, 640, 640] | [1, 1, 640, 640] | ✅ | ✅ ppocrv6_det_fp16.bin | Dynamic dims fixed via --input_dim |
| ppocrv6_cls | [1, 3, 48, 192] | [1, 2] | ✅ | ✅ ppocrv6_cls_fp16.bin | Dynamic dims fixed via --input_dim |
| ppocrv6_rec | [1, 3, 48, 320] | [1, 40, 18710] | ✅ | ✅ ppocrv6_rec_fixed_fp16.bin | Required ONNX surgery: Transpose(5D)→Slice(axis0)→Squeeze replaced with Gather(axis2)→Transpose(4D) |

### ONNX Surgery Details (rec model)

The rec model contained a pattern `Reshape[1,40,3,8,15] → Transpose(perm=[2,0,3,1,4])[3,1,8,40,15] → Slice(axis=0) → Squeeze` (×2 groups, ×3 slices each) that failed QAIRT's 5D Slice validation ("Out[0] has incorrect dimension at index 3"). Fixed by replacing with `Gather(axis=2, idx=i)[1,40,8,15] → Transpose(perm=[0,2,1,3])[1,8,40,15]`, verified cosine = 1.000000 vs original ONNX.

## NPU Inference Benchmark (HTP v73, 30 runs after 5 warmup)

| Model | Cold Start (ms) | Warm p50 (ms) | Warm p95 (ms) | Warm Mean (ms) | Throughput (fps) |
|-------|-----------------|---------------|---------------|----------------|-------------------|
| ppocrv6_det | 243.4 | 26.46 | 26.76 | 26.49 | 37.7 |
| ppocrv6_cls | 16.7 | 1.41 | 1.46 | 1.41 | 708.1 |
| ppocrv6_rec | 29.1 | 13.18 | 14.07 | 13.32 | 75.1 |

### Estimated OCR Pipeline Latency

Per-text-line pipeline (det + cls + rec, warm p50): **41.05 ms** (~24 fps)

- det: 26.46 ms (text detection on 640×640)
- cls: 1.41 ms (direction classification)
- rec: 13.18 ms (text recognition)

## Cosine Similarity Summary

Cosine Similarity (ONNX vs FP16): 0.996700
Cosine Similarity (ONNX vs FP16): 0.999999
Cosine Similarity (ONNX vs FP16): 0.999659

### Per-model detail

| Model | Cosine (NPU FP16 vs ONNX CPU) | Threshold | Verdict |
|-------|-------------------------------|-----------|---------|
| ppocrv6_det | 0.996700 | ≥ 0.99 | ✅ PASS |
| ppocrv6_cls | 0.999999 | ≥ 0.99 | ✅ PASS |
| ppocrv6_rec | 0.999659 | ≥ 0.99 | ✅ PASS |

## Verdict

**PASS** — All 3 models successfully converted to cross-platform DLC + HTP v73 context binary, with NPU inference verified and cosine similarity above the FP16 threshold (≥ 0.99).

## Artifacts

```
C:\WoS_AI\ppocrv6_det\output\ppocrv6_det_fp16.bin
C:\WoS_AI\ppocrv6_det\output\ppocrv6_det.dlc
C:\WoS_AI\ppocrv6_cls\output\ppocrv6_cls_fp16.bin
C:\WoS_AI\ppocrv6_cls\output\ppocrv6_cls.dlc
C:\WoS_AI\ppocrv6_rec\output\ppocrv6_rec_fixed_fp16.bin
C:\WoS_AI\ppocrv6_rec\output\ppocrv6_rec_fixed.dlc
C:\WoS_AI\ppocrv6_rec\ppocrv6_rec_fixed.onnx  (patched ONNX)
```
