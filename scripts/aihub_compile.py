#!/usr/bin/env python3
"""Compile an ONNX model to a TFLite file for the IQ-9075's NPU with Qualcomm AI Hub (float).

    ~/qai-hub-env/bin/python scripts/aihub_compile.py MODEL.onnx INPUT_NAME models/NAME.tflite

Needs an AI Hub account. Writes the job ids next to the model, NAME.jobs.json.
"""
import json, pathlib, sys
import qai_hub as hub

src, name, out = sys.argv[1], sys.argv[2], pathlib.Path(sys.argv[3])
job = hub.submit_compile_job(model=src, device=hub.Device(attributes="chipset:qualcomm-qcs9075"), name=out.stem,
                             input_specs={name: ((1, 3, 640, 640), "float32")},
                             options=f"--target_runtime tflite --force_channel_last_input {name}")
print(job.job_id, flush=True)
s = job.wait()
print(s.code, s.message or "")
if s.success:
    out.parent.mkdir(exist_ok=True)
    print(job.get_target_model().download(str(out)))
    out.with_suffix(".jobs.json").write_text(json.dumps({"compile": job.job_id, "source": pathlib.Path(src).name}))
else:
    sys.exit(1)
