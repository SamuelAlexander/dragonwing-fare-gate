#!/usr/bin/env python3
"""Score the lane counter on the Juelich runs: every true crossing against every counted one.

    uv run --with numpy --with opencv-python-headless scripts/score_real.py DET_DIR MODEL RUN [RUN ...] [--csv OUT.csv] [--set reach=0.9 ...]

A head that was hidden is counted late; it is matched at the time the counter says it crossed (--late: at the time it was counted).
A counted crossing matches the nearest true one within 0.5 s and 0.35 m along the line. Leftover counts are extra people
(false alarms), leftover true crossings are misses. Pair: two people in a row whose heads were 0.6 m apart or less when
the second one crossed; it is right when both were counted.
"""
import argparse, csv, json, pathlib, sys
import cv2, numpy as np
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from app.counter import LaneCounter, Settings
ROOT = pathlib.Path(__file__).resolve().parents[1]; REAL = pathlib.Path.home() / "Datasets/fare-gate/real"; FPS = 29.97 / 2
G = json.loads((ROOT / "results/geometry/juelich.json").read_text())


def run(det, model, r, s):
    T = json.loads((REAL / f"{r}.json").read_text())["crossings"]
    c = LaneCounter(G["line"], G["out"], s); got = []
    kind = "body" if model.startswith("person") else "head"
    for l in open(det / f"{r}.{model}.jsonl"):
        d = json.loads(l); H = [tuple(b[1:]) for b in d["d"] if b[0] == kind]
        got += [(d["f"] - (0 if LATE else c.ago.get(i, 0)), a, k, i) for i, k, a in c.update(d["f"], H)]
    ins = [g for g in got if g[2] == "in"]
    L = np.array(G["line"]); w = 0.9
    cand = sorted((abs(g[0] - t["frame"]) / FPS + abs((0.5 - g[1]) * w * SIGN - t["y"]), i, j) for i, g in enumerate(ins) for j, t in enumerate(T)
                  if abs(g[0] - t["frame"]) / FPS <= 0.5 and abs((0.5 - g[1]) * w * SIGN - t["y"]) <= 0.35)
    ui, uj = set(), set()
    for _, i, j in cand:
        if i not in ui and j not in uj: ui.add(i); uj.add(j)
    pairs = [(j, t["gap_m"]) for j, t in enumerate(T) if j and t.get("gap_m", 9) <= 0.6]
    ok = [(g, j in uj and j - 1 in uj) for j, g in pairs]
    return {"run": r, "true": len(T), "counted": len(ins), "missed": len(T) - len(uj), "extra": len(ins) - len(ui), "back": len(got) - len(ins),
            "pairs": len(pairs), "pairs_ok": sum(o for _, o in ok)}, ok


# along = 0 at the line's first point, which is world y = -0.45
SIGN = -1; LATE = "--late" in sys.argv

if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("det"); ap.add_argument("model"); ap.add_argument("runs", nargs="+")
    ap.add_argument("--csv"); ap.add_argument("--set", nargs="*", default=[]); ap.add_argument("--late", action="store_true"); a = ap.parse_args()
    s = Settings()
    for kv in a.set: k, v = kv.split("="); setattr(s, k, type(getattr(s, k))(float(v)))
    R, P = [], []
    for r in a.runs: x, p = run(pathlib.Path(a.det), a.model, r, s); R.append(x); P += p
    t = {k: sum(x[k] for x in R) for k in R[0] if k != "run"}
    if a.csv:
        with open(a.csv, "w", newline="") as f: w = csv.DictWriter(f, R[0].keys()); w.writeheader(); w.writerows(R)
    for lo, hi in ((0, .4), (.4, .5), (.5, .6)):
        q = [o for g, o in P if lo < g <= hi]; q and print(f"  pairs {lo}-{hi} m: {sum(q)} of {len(q)}")
    print(f"{a.model}: {t['true']} true, {t['counted']} counted, {t['missed']} missed, {t['extra']} extra ({100 * t['extra'] / t['true']:.1f} per 100), "
          f"close pairs {t['pairs_ok']} of {t['pairs']} ({100 * t['pairs_ok'] / max(1, t['pairs']):.0f} %)")
