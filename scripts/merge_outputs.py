#!/usr/bin/env python3
"""Join each grid's score map with its class maps, so the head model has 6 outputs in place of 9. IMSDK takes at most 8 tensors a model.

    uv run --python 3.12 --with ai-edge-litert --with numpy scripts/merge_outputs.py models/heads_w8a8.tflite models/heads_w8a8_6out.tflite

Only three CONCATENATION steps are added. Both inputs and the result have the same scale and offset, so no value changes: the check at the
end runs both files on the same random picture on the CPU and compares every number.
"""
import sys
import numpy as np
import flatbuffers
from ai_edge_litert import schema_py_generated as S
from ai_edge_litert.interpreter import Interpreter
src, dst = sys.argv[1:3]
m = S.ModelT.InitFromPackedBuf(bytearray(open(src, "rb").read()), 0); g = m.subgraphs[0]; T = g.tensors
name = lambda i: (T[i].name.decode() if isinstance(T[i].name, bytes) else T[i].name)
code = next((i for i, c in enumerate(m.operatorCodes) if c.builtinCode == S.BuiltinOperator.CONCATENATION), None)
if code is None:
    c = S.OperatorCodeT(); c.builtinCode = c.deprecatedBuiltinCode = S.BuiltinOperator.CONCATENATION; c.version = 2; m.operatorCodes.append(c); code = len(m.operatorCodes) - 1
outs = list(g.outputs); by = {(int(T[i].shape[1]), int(T[i].shape[2])): i for i in outs}; new = []
for s in (80, 40, 20):
    a, b = by[1, s], by[3, s]; qa, qb = T[a].quantization, T[b].quantization
    assert T[a].type == T[b].type and list(qa.scale) == list(qb.scale) and list(qa.zeroPoint) == list(qb.zeroPoint), f"scales differ at {s}"
    t = S.TensorT(); t.name = f"scores_{s}".encode(); t.shape = np.array([1, 4, s, s], np.int32); t.type = T[a].type; t.buffer = len(m.buffers); m.buffers.append(S.BufferT()); t.hasRank = True
    q = S.QuantizationParametersT(); q.scale, q.zeroPoint = np.array(qa.scale, np.float32), np.array(qa.zeroPoint, np.int64); t.quantization = q; T.append(t)
    op = S.OperatorT(); op.opcodeIndex = code; op.inputs = np.array([a, b], np.int32); op.outputs = np.array([len(T) - 1], np.int32)
    op.builtinOptionsType = S.BuiltinOptions.ConcatenationOptions; o = S.ConcatenationOptionsT(); o.axis = 1; op.builtinOptions = o; g.operators.append(op)
    new += [by[4, s], len(T) - 1]
print("outputs:", [name(i) for i in outs], "->", [name(i) for i in new]); g.outputs = np.array(new, np.int32)
for d in m.signatureDefs or []: d.outputs = [x for x in d.outputs if x.tensorIndex in new]
f = flatbuffers.Builder(1024); f.Finish(m.Pack(f), b"TFL3"); open(dst, "wb").write(f.Output())


def run(p, x):
    it = Interpreter(model_path=p, num_threads=4); it.allocate_tensors(); it.set_tensor(it.get_input_details()[0]["index"], x); it.invoke()
    return [it.get_tensor(d["index"]) for d in sorted(it.get_output_details(), key=lambda d: d["index"])]


def rows(o):        # per grid: box, score, classes as one (8, H, W) block, whatever the file's output order
    r = {}
    for t in o: r.setdefault(t.shape[2], []).append(t)
    return {s: v for s, v in r.items()}


x = np.random.default_rng(1).integers(-128, 128, (1, 640, 640, 3), np.int8); A, B = rows(run(src, x)), rows(run(dst, x))
for s in (80, 40, 20):
    box, score, cls = (next(t for t in A[s] if t.shape[1] == c) for c in (4, 1, 3)); joined = np.concatenate([score, cls], 1)
    ok = len(B[s]) == 2 and any(np.array_equal(t, box) for t in B[s]) and any(np.array_equal(t, joined) for t in B[s])
    print(f"grid {s}: {'identical' if ok else 'DIFFERENT'}"); ok or sys.exit(1)
