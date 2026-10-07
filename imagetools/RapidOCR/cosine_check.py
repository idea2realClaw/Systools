"""Compute cosine similarity: NPU output vs ONNX CPU baseline."""
import sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.stderr.reconfigure(encoding="utf-8", errors="replace")

import numpy as np
import onnxruntime as ort

MODELS = [
    {"name": "ppocrv6_det", "onnx": r"C:\WoS_AI\ppocrv6_det\ppocrv6_det.onnx",
     "dir": r"C:\WoS_AI\ppocrv6_det"},
    {"name": "ppocrv6_cls", "onnx": r"C:\WoS_AI\ppocrv6_cls\ppocrv6_cls.onnx",
     "dir": r"C:\WoS_AI\ppocrv6_cls"},
    {"name": "ppocrv6_rec", "onnx": r"C:\WoS_AI\ppocrv6_rec\ppocrv6_rec_fixed.onnx",
     "dir": r"C:\WoS_AI\ppocrv6_rec"},
]

for m in MODELS:
    inp = np.load(f"{m['dir']}\\npu_input.npy")
    npu_out = np.load(f"{m['dir']}\\npu_output.npy")

    sess = ort.InferenceSession(m["onnx"], providers=["CPUExecutionProvider"])
    onnx_inp_name = sess.get_inputs()[0].name
    onnx_out = sess.run(None, {onnx_inp_name: inp})[0].astype(np.float32)

    cos = float(np.dot(npu_out.flatten(), onnx_out.flatten()) /
                (np.linalg.norm(npu_out) * np.linalg.norm(onnx_out)))

    print(f"{m['name']}: cosine = {cos:.6f}  (onnx shape={onnx_out.shape}, npu shape={npu_out.shape})")
