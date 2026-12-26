#!/usr/bin/env python3
"""Can the head box tell a short person from a tall one? Box width gives the distance, the pixel gives the ray, together they give a height.

    uv run --with pyyaml --with numpy scripts/height_check.py RENDER_ROOT DET_DIR TAG SCENE [SCENE ...]     (tuning scenes only)
Each true person: their detected heads within 1.2 m of the gate line, the median height, against the scripted stature. Prints the spread.
"""
import json, pathlib, sys
import numpy as np
from oracle import heads
from score_synth import camera
root, det, tag, scenes = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2]), sys.argv[3], sys.argv[4:]


def ray(c, u, v):
    """Unit direction through pixel (u, v) of the render, and the focal length in pixels."""
    p, l = np.array(c["pos"], float), np.array(c["look_at"], float); W, H = c["size"]; f = c["lens_mm"] / c.get("sensor_mm", 36) * max(W, H)
    z = (l - p) / np.linalg.norm(l - p); x = np.cross(z, [0, 0, 1]); x /= np.linalg.norm(x); y = np.cross(z, x)
    d = z * f + x * (u - W / 2) + y * (v - H / 2); return p, d / np.linalg.norm(d), f, z


R = []
for n in scenes:
    plan = json.loads((root / n / "plan.json").read_text()); c = json.loads((root / n / "projection.json").read_text())["camera"]; to = camera(c); k = c["size"][0] / 640
    D = {r["f"]: [b for b in r["d"] if b[0] == "head" and b[1] >= .35] for r in map(json.loads, open(det / f"{n}.{tag}.jsonl"))}; Z = {}
    for f in range(plan["frames"]):
        for p in plan["people"]:
            t = p["track"]
            if not t["visible"][f] or abs(t["y"][f] - 6) > 1.2: continue
            h = heads({**plan, "people": [p]}, to, f, False)
            if not h: continue
            cx, cy, w = (h[0][1] + h[0][3]) / 2, (h[0][2] + h[0][4]) / 2, h[0][3] - h[0][1]
            m = [(np.hypot((b[2] + b[4]) / 2 * k - cx, (b[3] + b[5]) / 2 * k - cy), b) for b in D.get(f, [])]; m = [x for x in m if x[0] < .5 * w]
            if not m: continue
            b = min(m)[1]; pos, d, fpx, z = ray(c, (b[2] + b[4]) / 2 * k, (b[3] + b[5]) / 2 * k); s = fpx * 0.27 / ((b[4] - b[2]) * k)
            Z.setdefault(p["id"], []).append((pos + d * s / (d @ z))[2] + 0.10)
    for p in plan["people"]:
        if len(Z.get(p["id"], [])) >= 3: R.append((n, p["id"], p["body"]["stature_cm"], 100 * np.median(Z[p["id"]]), len(Z[p["id"]]), p["body"]["hair"]))
E = np.array([r[3] - r[2] for r in R]); print(f"{len(R)} people: estimate minus true, median {np.median(E):.0f} cm, spread (sd) {E.std():.0f} cm, worst {E.min():.0f} to {E.max():.0f}; correlation {np.corrcoef([r[2] for r in R], [r[3] for r in R])[0, 1]:.2f}")
for r in sorted(R, key=lambda r: r[2]): print("  ", r[0], r[1], r[2], round(r[3]), f"n={r[4]}", r[5])
