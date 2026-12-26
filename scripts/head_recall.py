#!/usr/bin/env python3
"""Per-frame check on the Juelich crop: how many true heads near the gap does a model see, and how sure is it?
    uv run --with numpy --with opencv-python-headless scripts/head_recall.py DET_DIR MODEL RUN [RUN ...]"""
import json, pathlib, sys
import cv2, numpy as np
ROOT = pathlib.Path(__file__).resolve().parents[1]; REAL = pathlib.Path.home() / "Datasets/fare-gate/real"
H = np.array(json.loads((ROOT / "results/geometry/juelich.json").read_text())["H"], np.float32)
det, m, runs = pathlib.Path(sys.argv[1]), sys.argv[2], sys.argv[3:]; S = []; extra = []
kind = "body" if m.startswith("person") else "head"
for r in runs:
    T = json.loads((REAL / f"{r}.json").read_text())["heads"]
    for l in open(det / f"{r}.{m}.jsonl"):
        d = json.loads(l); t = [(x, y) for _, x, y, z in T.get(str(d["f"]), []) if -0.8 < x < 1.1]
        if not t: continue
        q = cv2.perspectiveTransform(np.array(t, np.float32).reshape(-1, 1, 2), H).reshape(-1, 2)
        for x, y in q:
            S.append(max([b[1] for b in d["d"] if b[0] == kind and ((b[2] + b[4]) / 2 - x) ** 2 + ((b[3] + b[5]) / 2 - y) ** 2 < (60 if kind == "body" else 35) ** 2], default=0))
S = np.array(S); print(m, len(S), "true heads;", {f">={t}": round(float((S >= t).mean()), 3) for t in (.1, .2, .3, .5, .7)})
