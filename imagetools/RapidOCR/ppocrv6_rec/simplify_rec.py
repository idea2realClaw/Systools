"""Simplify PP-OCRv6 rec ONNX to resolve dynamic-dim Slice issues."""
import onnx
from onnxsim import simplify

model = onnx.load(r'C:\WoS_AI\ppocrv6_rec\ppocrv6_rec.onnx')

# Simplify with fixed input shape
model_sim, check = simplify(
    model,
    overwrite_input_shapes={'x': [1, 3, 48, 320]}
)

if check:
    onnx.save(model_sim, r'C:\WoS_AI\ppocrv6_rec\ppocrv6_rec_sim.onnx')
    print("[OK] Simplified model saved: ppocrv6_rec_sim.onnx")
    # Print new I/O
    for inp in model_sim.graph.input:
        dims = [d.dim_value or d.dim_param for d in inp.type.tensor_type.shape.dim]
        print(f"  Input: {inp.name} shape={dims}")
    for out in model_sim.graph.output:
        dims = [d.dim_value or d.dim_param for d in out.type.tensor_type.shape.dim]
        print(f"  Output: {out.name} shape={dims}")
else:
    print("[FAIL] Simplification check failed")
