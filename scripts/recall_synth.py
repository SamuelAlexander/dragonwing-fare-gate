#!/usr/bin/env python3
"""How well the detector sees each true head near the gate line, by score. Rendered scenes, tuning only.

    uv run --with pyyaml --with numpy --with opencv-python-headless scripts/recall_synth.py RENDER_ROOT DET_DIR SCENE [--sheet OUT.jpg]
True head: from the script's path and body height, inside 1.2 m of the gate line, not over half covered by a nearer head. Matched
when the centers are within 0.7 head widths. False: a detection near no true head at all.
"""
import argparse, json, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import numpy as np
from oracle import heads
from score_synth import camera
ap = argparse.ArgumentParser(); ap.add_argument("root"); ap.add_argument("det"); ap.add_argument("scene"); ap.add_argument("--sheet"); ap.add_argument("--tag", default="heads_npu"); a = ap.parse_args()
d = pathlib.Path(a.root) / a.scene; plan = json.loads((d / "plan.json").read_text()); to = camera(json.loads((d / "projection.json").read_text())["camera"]); k = 640 / plan["size"][0]
D = {r["f"]: [b for b in r["d"] if b[0] == "head"] for r in map(json.loads, open(pathlib.Path(a.det) / f"{a.scene}.{a.tag}.jsonl"))}
C = lambda b: ((b[-4] + b[-2]) / 2, (b[-3] + b[-1]) / 2)
LONG = {p["id"]: p["body"]["hair"].startswith("long") for p in plan["people"]}; rec = {"leader": [], "follower": []}; fp = []; dxy = []
for f in range(plan["frames"]):
    allh = [tuple(v * k for v in h[1:]) for h in heads(plan, to, f, False)]
    for p in plan["people"]:
        t = p["track"]
        if not t["visible"][f] or abs(t["y"][f] - 6) > 1.2: continue
        solo = {**plan, "people": [p]}; h = heads(solo, to, f, False)
        if not h or h[0] not in heads(plan, to, f, True): continue
        b = [v * k for v in h[0][1:]]; c = C(b); w = b[2] - b[0]; m = [(q[1], C(q)[0] - c[0], C(q)[1] - c[1], (q[4] - q[2]) / w) for q in D.get(f, []) if np.hypot(C(q)[0] - c[0], C(q)[1] - c[1]) < 0.7 * w]
        rec["leader" if p["id"][0] == "a" else "follower"].append((max(m)[0] if m else 0.0, p["id"], f, round(t["y"][f] - 6, 2)))
        if m: dxy.append(max(m)[1:])
    for q in D.get(f, []):
        if all(np.hypot(C(q)[0] - C(b)[0], C(q)[1] - C(b)[1]) > 0.9 * (b[2] - b[0]) for b in allh): fp.append(q[1])
for w, r in rec.items():
    s = np.array([x[0] for x in r]); print(f"{a.scene} {w}: {len(s)} heads, seen at " + ", ".join(f"{t}: {100 * (s >= t).mean():.0f} %" for t in (.1, .2, .35, .5)))
for long in (0, 1):
    q = [x for r in rec.values() for x in r if LONG[x[1]] == bool(long)]; s = np.array([x[0] for x in q])
    print(f"{a.scene} {'long' if long else 'short'} hair: {len({x[1] for x in q})} people, {len(s)} heads, seen at " + ", ".join(f"{t}: {100 * (s >= t).mean():.0f} %" for t in (.1, .2, .35, .5)))
o = np.median(np.array(dxy), 0); print(f"{a.scene}: detected center off by {o[0]:.1f}, {o[1]:.1f} px, width {o[2]:.2f} of the assumed 0.26 m; false heads over 0.35: {sum(p >= .35 for p in fp)} in {plan['frames']} frames")
bad = sorted({x[1] for r in rec.values() for x in r}, key=lambda i: np.mean([x[0] >= .35 for r in rec.values() for x in r if x[1] == i])); print("  least seen:", ", ".join(f"{i} {100 * np.mean([x[0] >= .35 for r in rec.values() for x in r if x[1] == i]):.0f} %" for i in bad[:6]))
if a.sheet:
    import cv2
    v = cv2.VideoCapture(str(d / "clip.mp4")); T = []
    for f in (50, 62, 80, 92, 104, 122):
        v.set(cv2.CAP_PROP_POS_FRAMES, f); im = v.read()[1]
        for h in heads(plan, to, f, False): cv2.rectangle(im, *[tuple(int(z) for z in q) for q in (h[1:3], h[3:5])], (0, 200, 255), 1)
        for q in D[f]:
            if q[1] >= .15: cv2.rectangle(im, *[tuple(int(z / k) for z in u) for u in (q[2:4], q[4:6])], (60, 220, 60) if q[1] >= .35 else (60, 60, 230), 3); cv2.putText(im, f"{q[1]:.2f}", (int(q[2] / k), int(q[3] / k) - 6), 0, .7, (255, 255, 255), 2)
        T.append(cv2.resize(im, (560, 560), interpolation=cv2.INTER_AREA))
    cv2.imwrite(a.sheet, np.vstack([np.hstack(T[:3]), np.hstack(T[3:])]))
