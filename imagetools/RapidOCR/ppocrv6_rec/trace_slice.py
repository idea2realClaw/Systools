"""Trace the graph around Slice.4 to understand the pattern."""
import onnx
import numpy as np
from onnx import numpy_helper

model = onnx.load(r'C:\WoS_AI\ppocrv6_rec\ppocrv6_rec_sim.onnx')
graph = model.graph

# Build maps
node_by_output = {}
for node in graph.node:
    for out in node.output:
        node_by_output[out] = node

init_map = {i.name: numpy_helper.to_array(i) for i in graph.initializer}
vi_map = {vi.name: vi for vi in graph.value_info}

def get_shape(name):
    if name in vi_map:
        return [d.dim_value or d.dim_param for d in vi_map[name].type.tensor_type.shape.dim]
    return None

def get_dtype(name):
    if name in vi_map:
        return vi_map[name].type.tensor_type.elem_type
    return None

# Trace Slice.4 and its neighbors
target_slices = ['Slice.4', 'Slice.6', 'Slice.8']
for sname in target_slices:
    for node in graph.node:
        if node.name == sname:
            print(f"\n=== {sname} ===")
            print(f"  op: {node.op_type}")
            print(f"  inputs: {list(node.input)}")
            print(f"  outputs: {list(node.output)}")
            # Print initializer values
            for inp in node.input[1:]:
                if inp in init_map:
                    print(f"    {inp} = {init_map[inp].tolist()}")
            # Input tensor shape
            data_inp = node.input[0]
            print(f"  data input '{data_inp}' shape: {get_shape(data_inp)}, dtype: {get_dtype(data_inp)}")
            # Output shape
            for out in node.output:
                print(f"  output '{out}' shape: {get_shape(out)}, dtype: {get_dtype(out)}")
            # Who produces the data input?
            if data_inp in node_by_output:
                prod = node_by_output[data_inp]
                print(f"  produced by: {prod.name} ({prod.op_type})")
                print(f"    producer inputs: {list(prod.input)}")
            # Who consumes the output?
            for consumer in graph.node:
                if sname.replace('Slice.', 'Slice.') in [o for o in node.output]:
                    pass
            break

# Find consumers of Slice.4/6/8 outputs
print("\n=== Consumers of Slice outputs ===")
slice_outputs = set()
for node in graph.node:
    if node.name in target_slices:
        slice_outputs.update(node.output)

for node in graph.node:
    for inp in node.input:
        if inp in slice_outputs:
            print(f"  {node.name} ({node.op_type}) consumes '{inp}'")

# Also check the Transpose that feeds the slices
print("\n=== Transpose feeding slices ===")
for node in graph.node:
    if node.name == 'Slice.4':
        data_inp = node.input[0]
        if data_inp in node_by_output:
            t = node_by_output[data_inp]
            print(f"  {t.name} ({t.op_type})")
            print(f"  inputs: {list(t.input)}")
            print(f"  outputs: {list(t.output)}")
            for inp in t.input:
                print(f"    '{inp}' shape: {get_shape(inp)}")
            for out in t.output:
                print(f"    '{out}' shape: {get_shape(out)}")
            # Check Transpose perm
            for attr in t.attribute:
                if attr.name == 'perm':
                    print(f"    perm: {list(attr.ints)}")
