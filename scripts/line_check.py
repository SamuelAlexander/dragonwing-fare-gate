#!/usr/bin/env python3
"""Does the counting line still sit where the gap is? True head positions through the frozen floor-to-pixel matrix, against the detected heads.

    uv run --with numpy scripts/line_check.py DET_DIR TAG RUN [RUN ...]

For every true head near the gap: the offset to the nearest detected head within 120 px (sure ones, score over 0.5). Prints the median offset along and
across the walk, and the median distance, per session. A camera that moved shows as a steady offset; the scores are not looked at.
"""
import json, pathlib, sys
import numpy as np
ROOT = pathlib.Path(__file__).resolve().parents[1]; REAL = pathlib.Path.home() / "Datasets/fare-gate/real"
H = np.array(json.loads((ROOT / "results/geometry/juelich.json").read_text())["H"]); S = {}
for r in sys.argv[3:]:
    T = json.loads((REAL / f"{r}.json").read_text())["heads"]
    for l in open(pathlib.Path(sys.argv[1]) / f"{r}.{sys.argv[2]}.jsonl"):
        d = json.loads(l); h = np.array([((b[2] + b[4]) / 2, (b[3] + b[5]) / 2) for b in d["d"] if b[0] == "head" and b[1] > 0.5])
        t = np.array([(x, y, 1) for _, x, y, z in T.get(str(d["f"]), []) if -0.8 < x < 1.0 and abs(y) < 0.6])
        if not len(h) or not len(t): continue
        q = t @ H.T; q = q[:, :2] / q[:, 2:]; D = h[None] - q[:, None]; n = np.hypot(D[..., 0], D[..., 1]); j = n.argmin(1); i = n.argmin(0)
        S.setdefault(r[:3], []).extend([*D[a, j[a]], n[a, j[a]]] for a in range(len(q)) if n[a, j[a]] < 120 and i[j[a]] == a)
for k, v in S.items(): v = np.array(v); m = np.median(v, 0); print(f"{k}: {len(v)} heads matched, median offset x {m[0]:+.1f} y {m[1]:+.1f} px, distance median {m[2]:.1f} px, 90 % within {np.percentile(v[:, 2], 90):.1f}")
