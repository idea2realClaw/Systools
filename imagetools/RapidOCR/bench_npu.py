"""
RapidOCR PP-OCRv6 NPU Inference Benchmark
Tests all 3 models (det, cls, rec) on NPU via QNNContext.
Measures: cold start, warm p50/p95 latency, throughput.
Also computes cosine similarity vs ONNX CPU baseline.
"""
import sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.stderr.reconfigure(encoding="utf-8", errors="replace")

import time
import numpy as np

# ── Model configs ──────────────────────────────────────────────
MODELS = [
    {
        "name": "ppocrv6_det",
        "bin": r"C:\WoS_AI\ppocrv6_det\output\ppocrv6_det_fp16.bin",
        "onnx": r"C:\WoS_AI\ppocrv6_det\ppocrv6_det.onnx",
        "input_shape": (1, 3, 640, 640),
        "input_name": "x",
    },
    {
        "name": "ppocrv6_cls",
        "bin": r"C:\WoS_AI\ppocrv6_cls\output\ppocrv6_cls_fp16.bin",
        "onnx": r"C:\WoS_AI\ppocrv6_cls\ppocrv6_cls.onnx",
        "input_shape": (1, 3, 48, 192),
        "input_name": "x",
    },
    {
        "name": "ppocrv6_rec",
        "bin": r"C:\WoS_AI\ppocrv6_rec\output\ppocrv6_rec_fixed_fp16.bin",
        "onnx": r"C:\WoS_AI\ppocrv6_rec\ppocrv6_rec_fixed.onnx",
        "input_shape": (1, 3, 48, 320),
        "input_name": "x",
    },
]

WARMUP = 5
BENCH_RUNS = 30


def cosine_sim(a, b):
    a, b = a.flatten(), b.flatten()
    return float(np.dot(a, b) / (np.linalg.norm(a) * np.linalg.norm(b)))


def bench_npu(cfg):
    """Run NPU inference benchmark for one model."""
    from qai_appbuilder import QNNContext, QNNConfig, Runtime

    # Initialize HTP backend (sets global backend/system lib paths)
    QNNConfig.Config(runtime=Runtime.HTP)

    shape = cfg["input_shape"]
    inp_data = np.random.randn(*shape).astype(np.float32)

    print(f"\n{'='*60}")
    print(f"  {cfg['name']}  |  input {shape}")
    print(f"{'='*60}")

    # ── Cold start (includes model load) ──
    t0 = time.perf_counter()
    ctx = QNNContext(model_path=cfg["bin"])
    cold_ms = (time.perf_counter() - t0) * 1000
    print(f"  Cold start (load): {cold_ms:.1f} ms")

    # Check I/O
    in_shapes = ctx.getInputShapes()
    out_shapes = ctx.getOutputShapes()
    print(f"  Input shapes:  {in_shapes}")
    print(f"  Output shapes: {out_shapes}")

    # ── Warmup ──
    for _ in range(WARMUP):
        ctx.Inference([inp_data])

    # ── Benchmark ──
    latencies = []
    for _ in range(BENCH_RUNS):
        t0 = time.perf_counter()
        out = ctx.Inference([inp_data])
        latencies.append((time.perf_counter() - t0) * 1000)

    latencies.sort()
    p50 = latencies[len(latencies) // 2]
    p95 = latencies[int(len(latencies) * 0.95)]
    mean = np.mean(latencies)
    tput = 1000.0 / mean

    print(f"  Warm p50:  {p50:.2f} ms")
    print(f"  Warm p95:  {p95:.2f} ms")
    print(f"  Warm mean: {mean:.2f} ms")
    print(f"  Throughput: {tput:.1f} inferences/sec")

    npu_out = np.array(out[0], dtype=np.float32)

    # ── ONNX CPU baseline + cosine ──
    try:
        import onnxruntime as ort
        sess = ort.InferenceSession(cfg["onnx"], providers=["CPUExecutionProvider"])
        onnx_inp_name = sess.get_inputs()[0].name
        onnx_out = sess.run(None, {onnx_inp_name: inp_data})[0]
        cos = cosine_sim(npu_out, onnx_out)
        print(f"  Cosine (NPU vs ONNX CPU): {cos:.6f}")
    except Exception as e:
        cos = None
        print(f"  [WARN] ONNX baseline failed: {e}")

    del ctx
    return {"name": cfg["name"], "cold_ms": cold_ms, "p50": p50, "p95": p95,
            "mean": mean, "tput": tput, "cosine": cos}


def main():
    results = []
    for cfg in MODELS:
        r = bench_npu(cfg)
        results.append(r)

    # ── Summary table ──
    print(f"\n{'='*70}")
    print("  SUMMARY")
    print(f"{'='*70}")
    print(f"  {'Model':<20} {'Cold(ms)':>10} {'p50(ms)':>10} {'p95(ms)':>10} {'Tput(fps)':>10} {'Cosine':>10}")
    print(f"  {'-'*20} {'-'*10} {'-'*10} {'-'*10} {'-'*10} {'-'*10}")
    for r in results:
        cos_str = f"{r['cosine']:.6f}" if r['cosine'] is not None else "N/A"
        print(f"  {r['name']:<20} {r['cold_ms']:>10.1f} {r['p50']:>10.2f} {r['p95']:>10.2f} {r['tput']:>10.1f} {cos_str:>10}")

    # End-to-end OCR pipeline estimate (det + cls + rec per text line)
    det_p50 = results[0]["p50"]
    cls_p50 = results[1]["p50"]
    rec_p50 = results[2]["p50"]
    print(f"\n  Estimated per-text-line pipeline (det+cls+rec p50): {det_p50+cls_p50+rec_p50:.2f} ms")
    print(f"  (det={det_p50:.2f} + cls={cls_p50:.2f} + rec={rec_p50:.2f})")


if __name__ == "__main__":
    main()
