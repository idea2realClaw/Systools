"""Check the second Transpose+Slice pattern (Transpose.4 + Slice.12/14/16)."""
import onnx
import numpy as np
from onnx import numpy_helper

model = onnx.load(r'C:\WoS_AI\ppocrv6_rec\ppocrv6_rec_sim.onnx')
graph = model.graph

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

# Check Transpose.4
for node in graph.node:
    if node.name == 'Transpose.4':
        print(f"=== Transpose.4 ===")
        print(f"  inputs: {list(node.input)}")
        for inp in node.input:
            print(f"    '{inp}' shape: {get_shape(inp)}")
        for out in node.output:
            print(f"    '{out}' shape: {get_shape(out)}")
        for attr in node.attribute:
            if attr.name == 'perm':
                print(f"    perm: {list(attr.ints)}")

# Check Slice.12/14/16
for sname in ['Slice.12', 'Slice.14', 'Slice.16']:
    for node in graph.node:
        if node.name == sname:
            print(f"\n=== {sname} ===")
            print(f"  inputs: {list(node.input)}")
            for inp in node.input[1:]:
                if inp in init_map:
                    print(f"    {inp} = {init_map[inp].tolist()}")
            data_inp = node.input[0]
            print(f"  data '{data_inp}' shape: {get_shape(data_inp)}")
            for out in node.output:
                print(f"  output '{out}' shape: {get_shape(out)}")

# Check Squeeze.4/5/6 consumers
print("\n=== Squeeze nodes after Slice.12/14/16 ===")
for node in graph.node:
    if node.op_type == 'Squeeze' and node.name in ['Squeeze.4', 'Squeeze.5', 'Squeeze.6']:
        print(f"  {node.name}: inputs={list(node.input)}, outputs={list(node.output)}")
        for out in node.output:
            print(f"    output shape: {get_shape(out)}")
        # Who consumes?
        for consumer in graph.node:
            if any(o in consumer.input for o in node.output):
                print(f"    consumed by: {consumer.name} ({consumer.op_type})")

# Also check what consumes Squeeze.1/2/3 outputs
print("\n=== Consumers of Squeeze.1/2/3 ===")
for node in graph.node:
    if node.op_type == 'Squeeze' and node.name in ['Squeeze.1', 'Squeeze.2', 'Squeeze.3']:
        for out in node.output:
            print(f"  {node.name} output '{out}' shape: {get_shape(out)}")
            for consumer in graph.node:
                if out in consumer.input:
                    print(f"    consumed by: {consumer.name} ({consumer.op_type})")
