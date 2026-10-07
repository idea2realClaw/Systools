"""
Fix PP-OCRv6 rec ONNX: replace Transpose(5D)->Slice(axis0)->Squeeze pattern
with Gather(axis2)->Transpose(4D) which QAIRT handles correctly.

Pattern: Reshape[1,40,3,8,15] -> Transpose[2,0,3,1,4] -> [3,1,8,40,15]
         -> Slice(axis0, i:i+1) -> [1,1,8,40,15] -> Squeeze -> [1,8,40,15]

Fix:     Reshape[1,40,3,8,15] -> Gather(axis=2, idx=i) -> [1,40,8,15]
         -> Transpose[0,2,1,3] -> [1,8,40,15]
"""
import onnx
from onnx import helper, TensorProto, numpy_helper
import numpy as np

model = onnx.load(r'C:\WoS_AI\ppocrv6_rec\ppocrv6_rec_sim.onnx')
graph = model.graph

# Two groups to fix:
# Group 1: Transpose.1 -> Slice.4/6/8 -> Squeeze.1/2/3
#   source tensor: p2o.pd_op.reshape.54.0 [1,40,3,8,15]
#   final outputs: p2o.pd_op.slice.1.0, p2o.pd_op.slice.2.0, p2o.pd_op.slice.3.0
# Group 2: Transpose.4 -> Slice.12/14/16 -> Squeeze.4/5/6
#   source tensor: p2o.pd_op.reshape.56.0 [1,40,3,8,15]
#   final outputs: p2o.pd_op.slice.4.0, p2o.pd_op.slice.5.0, p2o.pd_op.slice.6.0

groups = [
    {
        'transpose': 'Transpose.1',
        'source': 'p2o.pd_op.reshape.54.0',
        'slices': [('Slice.4', 0), ('Slice.6', 1), ('Slice.8', 2)],
        'squeezes': ['Squeeze.1', 'Squeeze.2', 'Squeeze.3'],
        'final_outputs': ['p2o.pd_op.slice.1.0', 'p2o.pd_op.slice.2.0', 'p2o.pd_op.slice.3.0'],
    },
    {
        'transpose': 'Transpose.4',
        'source': 'p2o.pd_op.reshape.56.0',
        'slices': [('Slice.12', 0), ('Slice.14', 1), ('Slice.16', 2)],
        'squeezes': ['Squeeze.4', 'Squeeze.5', 'Squeeze.6'],
        'final_outputs': ['p2o.pd_op.slice.4.0', 'p2o.pd_op.slice.5.0', 'p2o.pd_op.slice.6.0'],
    },
]

nodes_to_remove = set()
new_nodes = []

for g in groups:
    nodes_to_remove.add(g['transpose'])
    
    for i, ((slice_name, idx), squeeze_name, final_out) in enumerate(
            zip(g['slices'], g['squeezes'], g['final_outputs'])):
        nodes_to_remove.add(slice_name)
        nodes_to_remove.add(squeeze_name)
        
        # Gather node: source[1,40,3,8,15] -> gather(axis=2, idx) -> [1,40,8,15]
        gather_out = f'gather_fix_{g["transpose"]}_{i}'
        idx_tensor = f'gather_idx_{g["transpose"]}_{i}'
        
        # Create index initializer
        idx_init = numpy_helper.from_array(
            np.array(idx, dtype=np.int64), name=idx_tensor)
        graph.initializer.append(idx_init)
        
        gather_node = helper.make_node(
            'Gather',
            inputs=[g['source'], idx_tensor],
            outputs=[gather_out],
            name=f'Gather_fix_{g["transpose"]}_{i}',
            axis=2
        )
        new_nodes.append(gather_node)
        
        # Transpose node: [1,40,8,15] -> perm[0,2,1,3] -> [1,8,40,15]
        trans_node = helper.make_node(
            'Transpose',
            inputs=[gather_out],
            outputs=[final_out],
            name=f'Transpose_fix_{g["transpose"]}_{i}',
            perm=[0, 2, 1, 3]
        )
        new_nodes.append(trans_node)

# Remove old nodes (protobuf repeated field: del + extend, not slice assign)
kept = [n for n in graph.node if n.name not in nodes_to_remove]
del graph.node[:]
graph.node.extend(kept)

# Add new nodes
graph.node.extend(new_nodes)

# Topological sort
# Simple topo sort
def topo_sort(graph):
    input_names = set()
    for inp in graph.input:
        input_names.add(inp.name)
    for init in graph.initializer:
        input_names.add(init.name)
    
    sorted_nodes = []
    produced = set(input_names)
    remaining = list(graph.node)
    
    max_iter = len(remaining) * 2
    iteration = 0
    while remaining and iteration < max_iter:
        iteration += 1
        progress = False
        next_remaining = []
        for node in remaining:
            if all(inp in produced or inp == '' for inp in node.input):
                sorted_nodes.append(node)
                for out in node.output:
                    produced.add(out)
                progress = True
            else:
                next_remaining.append(node)
        remaining = next_remaining
        if not progress:
            print(f"WARNING: no progress, {len(remaining)} nodes remaining")
            # Add remaining anyway
            sorted_nodes.extend(remaining)
            break
    
    del graph.node[:]
    graph.node.extend(sorted_nodes)

topo_sort(graph)

# Save
onnx.save(model, r'C:\WoS_AI\ppocrv6_rec\ppocrv6_rec_fixed.onnx')
print("[OK] Fixed model saved: ppocrv6_rec_fixed.onnx")

# Verify with onnx checker
onnx.checker.check_model(model)
print("[OK] ONNX checker passed")

# Verify with onnxruntime
import onnxruntime as ort
sess = ort.InferenceSession(r'C:\WoS_AI\ppocrv6_rec\ppocrv6_rec_fixed.onnx',
                            providers=['CPUExecutionProvider'])
inp = np.random.randn(1, 3, 48, 320).astype(np.float32)
out = sess.run(None, {'x': inp})
print(f"[OK] ORT inference: output shape = {out[0].shape}")

# Compare with original
sess_orig = ort.InferenceSession(r'C:\WoS_AI\ppocrv6_rec\ppocrv6_rec_sim.onnx',
                                  providers=['CPUExecutionProvider'])
out_orig = sess_orig.run(None, {'x': inp})
cos = np.dot(out[0].flatten(), out_orig[0].flatten()) / (
    np.linalg.norm(out[0]) * np.linalg.norm(out_orig[0]))
print(f"[OK] Cosine vs original: {cos:.6f}")
