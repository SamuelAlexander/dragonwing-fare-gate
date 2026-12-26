#!/usr/bin/env python3
"""Score the lane counter on rendered gate scenes with exact truth: one answer per pass.

    uv run --with numpy scripts/score_synth.py SCENE_DIR DET.jsonl --crop X Y SIZE [--head-z 1.5] [--csv OUT.csv] [--set ...]

SCENE_DIR has projection.json, plan.json and events_gt.jsonl from the studio's renderer. The counting line is the gate line
lifted to head height and projected into the picture. The exit side is the one in_dir points to in the picture. A pass is one
group of true crossings of the same lane, less than --group seconds apart. Each counted head goes to the nearest pass of its
lane, at most 1.5 s away; the ones left over are printed as stray, so nothing is counted twice or lost.
"""
import argparse, csv, json, math, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from app.counter import LaneCounter, Settings


def camera(c):
    p, l = c["pos"], c["look_at"]; f = [l[i] - p[i] for i in range(3)]; n = math.sqrt(sum(v * v for v in f)); f = [v / n for v in f]
    r = [f[1], -f[0], 0.0]; n = math.hypot(*r[:2]) or 1; r = [v / n for v in r]
    u = [r[1] * f[2] - r[2] * f[1], r[2] * f[0] - r[0] * f[2], r[0] * f[1] - r[1] * f[0]]
    W, H = c["size"]; k = c["lens_mm"] / c["sensor_mm"] * W

    def to(q):
        d = [q[i] - p[i] for i in range(3)]; z = sum(d[i] * f[i] for i in range(3))
        return W / 2 + k * sum(d[i] * r[i] for i in range(3)) / z, H / 2 - k * sum(d[i] * u[i] for i in range(3)) / z
    return to


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("scene"); ap.add_argument("det"); ap.add_argument("--crop", type=float, nargs=3, required=True)
    ap.add_argument("--head-z", type=float, default=1.5); ap.add_argument("--kind", default="head"); ap.add_argument("--group", type=float, default=1.2)
    ap.add_argument("--csv"); ap.add_argument("--set", nargs="*", default=[]); a = ap.parse_args()
    s = Settings()
    for kv in a.set: k, v = kv.split("="); setattr(s, k, type(getattr(s, k))(float(v)))
    d = pathlib.Path(a.scene); C = json.loads((d / "projection.json").read_text()); cam = C["camera"]; to = camera(cam); fps = cam["fps"]
    ev = [json.loads(l) for l in open(d / "events_gt.jsonl")]; X, Y, S = a.crop
    D = [json.loads(l) for l in open(a.det)]; rows = []; stray = 0
    DIRS = {"down": (0, 1), "up": (0, -1), "right": (1, 0), "left": (-1, 0)}
    px = lambda q: tuple((v - o) * 640 / S for v, o in zip(to(q), (X, Y)))
    for ln in C["lines"]:
        A, B = ln["a"], ln["b"]; M = [(A[0] + B[0]) / 2, (A[1] + B[1]) / 2]; n = math.hypot(B[0] - A[0], B[1] - A[1])
        m = px([*M, a.head_z]); o = px([M[0] - (B[1] - A[1]) / n * .5, M[1] + (B[0] - A[0]) / n * .5, a.head_z]); g = DIRS[ln["in_dir"]]
        if (o[0] - m[0]) * g[0] + (o[1] - m[1]) * g[1] < 0: o = (2 * m[0] - o[0], 2 * m[1] - o[1])
        c = LaneCounter((px([*A, a.head_z]), px([*B, a.head_z])), o, s); got = []
        for r in D: got += [r["f"] / fps for i, k, _ in c.update(r["f"], [tuple(b[1:]) for b in r["d"] if b[0] == a.kind]) if k == "in"]
        T = sorted((e["t"], e["person"]) for e in ev if e["event"] == "line_cross" and e["line"] == ln["name"]); G = []
        for t in T:
            if G and t[0] - G[-1][-1][0] < a.group: G[-1].append(t)
            else: G.append([t])
        away = lambda t, g: max(g[0][0] - t, t - g[-1][0], 0); hit = [0] * len(G)
        for t in got:
            k = min(range(len(G)), key=lambda i: away(t, G[i]), default=None)
            if k is None or away(t, G[k]) > 1.5: stray += 1
            else: hit[k] += 1
        for g, n in zip(G, hit):
            rows.append({"line": ln["name"], "t": g[0][0], "people": "+".join(p for _, p in g), "gap_s": round(g[-1][0] - g[0][0], 2), "true": len(g), "counted": n})
    for r in rows: print("  ", r)
    m = [r for r in rows if r["true"] > 1]; o = [r for r in rows if r["true"] == 1]
    print(f"pairs right {sum(r['counted'] == r['true'] for r in m)} of {len(m)}; singles right {sum(r['counted'] == 1 for r in o)} of {len(o)}, singles over-counted {sum(r['counted'] > 1 for r in o)}; stray counts {stray}")
    if a.csv:
        with open(a.csv, "w", newline="") as f: w = csv.DictWriter(f, rows[0].keys()); w.writeheader(); w.writerows(rows)
