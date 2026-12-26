#!/usr/bin/env python3
"""Fit floor metres to clip pixels for the Juelich gate crop, from head detections and the true head positions (tuning runs).

    uv run --with numpy --with opencv-python-headless scripts/juelich_fit.py DET_DIR RUN [RUN ...]

Writes results/geometry/juelich.json (3 x 3 matrix, line, gap edges) and an overlay, results/geometry/juelich.jpg.
"""
import json, pathlib, sys
import cv2, numpy as np
ROOT = pathlib.Path(__file__).resolve().parents[1]; REAL = pathlib.Path.home() / "Datasets/fare-gate/real"


def pairs(det, runs):
    P = []
    for r in runs:
        T = json.loads((REAL / f"{r}.json").read_text())["heads"]
        for l in open(det / f"{r}.heads.jsonl"):
            try: d = json.loads(l)
            except ValueError: break
            h = [((b[2] + b[4]) / 2, (b[3] + b[5]) / 2) for b in d["d"] if b[0] == "head" and b[1] > 0.5]
            t = [(x, y) for _, x, y, z in T.get(str(d["f"]), []) if -1.6 < x < 1.3 and abs(y) < 1.3]
            if h and t: P.append((np.array(t, np.float32), np.array(h, np.float32)))
    return P


def app(H, p): return cv2.perspectiveTransform(p.reshape(-1, 1, 2).astype(np.float32), H).reshape(-1, 2)


def fit(P, sign):
    H = np.array([[0, sign * 237, 320], [-237, 0, 415], [0, 0, 1]], np.float32)
    for lim in (120, 90, 60, 40, 30, 20, 20):
        A, B = [], []
        for t, h in P:
            q = app(H, t); d = np.hypot(*(q[:, None] - h[None]).transpose(2, 0, 1)); j = d.argmin(1); i = d.argmin(0)
            for a in range(len(t)):
                if d[a, j[a]] < lim and i[j[a]] == a: A.append(t[a]); B.append(h[j[a]])
        if len(A) < 12: return None
        H = cv2.findHomography(np.array(A), np.array(B), cv2.RANSAC, lim / 2)[0].astype(np.float32)
    e = np.hypot(*(app(H, np.array(A)) - np.array(B)).T)
    return len(A), float(np.median(e)), float(np.percentile(e, 90)), H


if __name__ == "__main__":
    det, runs = pathlib.Path(sys.argv[1]), sys.argv[2:]
    P = pairs(det, runs); best = max((f for s in (1, -1) if (f := fit(P, s))), key=lambda f: f[0])
    n, med, p90, H = best
    line = app(H, np.array([[0.25, -0.45], [0.25, 0.45]])); out = app(H, np.array([[1.0, 0]]))[0]
    px = float(np.hypot(*(line[1] - line[0])) / 0.9)
    G = {"runs": runs, "matches": n, "median_px": round(med, 2), "p90_px": round(p90, 2), "px_per_m_at_head": round(px, 1),
         "H": np.round(H, 5).tolist(), "line": line.round(1).tolist(), "out": out.round(1).tolist()}
    o = ROOT / "results/geometry"; o.mkdir(parents=True, exist_ok=True); (o / "juelich.json").write_text(json.dumps(G, indent=1))
    print({k: v for k, v in G.items() if k != "H"})
    r = runs[0]; T = json.loads((REAL / f"{r}.json").read_text()); c = cv2.VideoCapture(str(REAL / f"{r}.mp4"))
    med_im = []
    for f in np.linspace(0, c.get(7) - 1, 30): c.set(1, int(f)); ok, i = c.read(); ok and med_im.append(i)
    empty = np.median(med_im, 0).astype(np.uint8)
    for v in T["heads"].values():
        for x, y in app(H, np.array([[a[1], a[2]] for a in v])): cv2.circle(empty, (int(x), int(y)), 2, (0, 90, 255), -1)
    cv2.line(empty, *[tuple(int(v) for v in p) for p in line], (255, 120, 0), 3)
    fr = int(T["crossings"][len(T["crossings"]) // 2]["frame"]); c.set(1, fr); ok, im = c.read()
    cv2.line(im, *[tuple(int(v) for v in p) for p in line], (255, 120, 0), 3)
    for x, y in app(H, np.array([[a[1], a[2]] for a in T["heads"][str(fr)]])): cv2.drawMarker(im, (int(x), int(y)), (0, 0, 255), cv2.MARKER_CROSS, 24, 3)
    cv2.imwrite(str(o / "juelich.jpg"), np.hstack([empty, im]))
