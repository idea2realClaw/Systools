import onnx
import numpy as np

model = onnx.load(r'C:\WoS_AI\ppocrv6_rec\ppocrv6_rec.onnx')

# Find all Slice nodes
print("=== Slice nodes ===")
for node in model.graph.node:
    if node.op_type == 'Slice':
        print(f'{node.name}: inputs={list(node.input)}, outputs={list(node.output)}')

# Find initializers that feed Slice nodes (starts, ends, axes, steps)
init_map = {i.name: i for i in model.graph.initializer}
print("\n=== Slice initializers ===")
for node in model.graph.node:
    if node.op_type == 'Slice':
        for inp in node.input[1:]:  # skip data input
            if inp in init_map:
                arr = np.frombuffer(init_map[inp].raw_data, dtype=np.int64)
                print(f'  {node.name} -> {inp} = {arr.tolist()}')

# Check value_info for dynamic dims
print("\n=== Input ===")
for inp in model.graph.input:
    print(f'  {inp.name}: {[d.dim_value or d.dim_param for d in inp.type.tensor_type.shape.dim]}')

print("\n=== Output ===")
for out in model.graph.output:
    print(f'  {out.name}: {[d.dim_value or d.dim_param for d in out.type.tensor_type.shape.dim]}')
