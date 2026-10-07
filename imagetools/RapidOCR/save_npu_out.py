"""Save NPU outputs for cosine comparison."""
import sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.stderr.reconfigure(encoding="utf-8", errors="replace")

import numpy as np
from qai_appbuilder import QNNContext, QNNConfig, Runtime

QNNConfig.Config(runtime=Runtime.HTP)

MODELS = [
    {"name": "ppocrv6_det", "bin": r"C:\WoS_AI\ppocrv6_det\output\ppocrv6_det_fp16.bin",
     "shape": (1, 3, 640, 640), "out_dir": r"C:\WoS_AI\ppocrv6_det"},
    {"name": "ppocrv6_cls", "bin": r"C:\WoS_AI\ppocrv6_cls\output\ppocrv6_cls_fp16.bin",
     "shape": (1, 3, 48, 192), "out_dir": r"C:\WoS_AI\ppocrv6_cls"},
    {"name": "ppocrv6_rec", "bin": r"C:\WoS_AI\ppocrv6_rec\output\ppocrv6_rec_fixed_fp16.bin",
     "shape": (1, 3, 48, 320), "out_dir": r"C:\WoS_AI\ppocrv6_rec"},
]

# Use fixed seed for reproducibility
np.random.seed(42)

for m in MODELS:
    inp = np.random.randn(*m["shape"]).astype(np.float32)
    np.save(f"{m['out_dir']}\\npu_input.npy", inp)
    ctx = QNNContext(model_path=m["bin"])
    out = ctx.Inference([inp])
    npu_out = np.array(out[0], dtype=np.float32)
    np.save(f"{m['out_dir']}\\npu_output.npy", npu_out)
    print(f"[OK] {m['name']}: input {inp.shape} -> output {npu_out.shape}")
    del ctx

print("[DONE] All NPU outputs saved.")
