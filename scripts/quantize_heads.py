#!/usr/bin/env python3
"""Make the 8-bit head detector for the IQ-9075's NPU with Qualcomm AI Hub.

    ~/qai-hub-env/bin/python scripts/quantize_heads.py CALIB.npy models/heads_w8a8.tflite

The float model returns garbage on the NPU, probably because it overflows 16-bit floats (not proven), so this 8-bit file is the one to deploy. The nine
raw outputs (box, objectness and class at each of three scales) stay separate: one shared 8-bit scale would flatten the
scores. CALIB.npy: N x 640 x 640 x 3 uint8 BGR frames. Writes the job ids next to the model.
"""
import json, pathlib, sys, tempfile
import numpy as np, onnx, qai_hub as hub
from onnx.utils import extract_model

calib, out = np.load(sys.argv[1]), pathlib.Path(sys.argv[2])
dev = hub.Device(attributes="chipset:qualcomm-qcs9075")
root = pathlib.Path(__file__).resolve().parents[1]
names = [f"/head/{n}_output_0" for i in range(3) for n in (f"reg_preds.{i}/Conv", *(("Sigmoid", "Sigmoid_1"), ("Sigmoid_2", "Sigmoid_3"), ("Sigmoid_4", "Sigmoid_5"))[i])]
nice = [f"{k}{s}" for s in (8, 16, 32) for k in ("box", "obj", "cls")]
tmp = pathlib.Path(tempfile.mkdtemp()) / "heads9.onnx"
extract_model(str(root / "models/heads.onnx"), str(tmp), ["input"], names)
m = onnx.load(tmp)
for n in m.graph.node:
    n.output[:] = [nice[names.index(o)] if o in names else o for o in n.output]
    n.input[:] = [nice[names.index(o)] if o in names else o for o in n.input]
for o in m.graph.output: o.name = nice[names.index(o.name)]
onnx.checker.check_model(m); onnx.save(m, tmp)
q = hub.submit_quantize_job(model=str(tmp), calibration_data={"input": [f.transpose(2, 0, 1)[None].astype(np.float32) for f in calib]},
                            weights_dtype=hub.QuantizeDtype.INT8, activations_dtype=hub.QuantizeDtype.INT8, name="heads9-w8a8")
print("quantize", q.job_id, flush=True); s = q.wait(); print(s.code, s.message or "", flush=True)
c = hub.submit_compile_job(model=q.get_target_model(), device=dev, name="heads9-w8a8-tflite", input_specs={"input": ((1, 3, 640, 640), "float32")},
                           options="--target_runtime tflite --force_channel_last_input input --quantize_io")
print("compile", c.job_id, flush=True); s = c.wait(); print(s.code, s.message or "", flush=True)
print(c.get_target_model().download(str(out)))
out.with_suffix(".jobs.json").write_text(json.dumps({"quantize": q.job_id, "compile": c.job_id, "calibration_frames": len(calib)}))
