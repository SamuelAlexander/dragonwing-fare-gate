#!/usr/bin/env python3
"""The whole app on a rendered scene: detected heads and simulated taps in, one answer per true pass out.

    uv run --with pyyaml --with numpy scripts/score_app.py RENDER_ROOT DET_DIR TAG SCENE [SCENE ...] [--head-z 1.5] [--set reach=0.9 ...] [--csv OUT.csv]

A true pass is one ticket holder and whoever follows them without a ticket (a pair, true 2), or one person with a ticket (true 1).
Every counted head goes to the nearest true crossing of its lane, at most 1.5 s away, each crossing once at most; the rest are extra
heads. A pair is right when both people were counted and nobody extra. A normal pass raises a false alarm when an extra head
lands on it. Pairs are also reported by the follower's hairstyle, because long loose hair from behind hides a head. TAG is the detector's file tag, e.g. heads_npu. person boxes: the top middle of the box stands in for the head.
"""
import argparse, csv, json, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1])); sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import yaml
from app.counter import Settings
from app.replay import App, replay
from oracle import lanes
from score_synth import camera
from taps import taps
ROOT = pathlib.Path(__file__).resolve().parents[1]


def frames(path, person):
    for l in open(path):
        r = json.loads(l); H = []
        for k, p, x1, y1, x2, y2 in r["d"]:
            if person and k == "body": w = (x2 - x1) * 0.45; m = (x1 + x2) / 2; H.append((p, m - w / 2, y1, m + w / 2, y1 + w * 1.3))
            elif not person and k == "head": H.append((p, x1, y1, x2, y2))
        yield r["f"], H


def one(root, det, tag, n, s, z):
    spec = yaml.safe_load((ROOT / f"specs/{n}.yaml").read_text()); C = json.loads((root / n / "projection.json").read_text())["camera"]; k = 640 / C["size"][0]
    app = App(lanes(spec, camera(C), z, k), s); got = []
    raw = app.gates.cross
    app.gates.cross = lambda lane, t, way="in", track=None, height_m=None, at=None: (got.append((lane, t, way)), raw(lane, t, way, track, height_m, at))[1]
    ev = replay(app, frames(det / f"{n}.{tag}.jsonl", tag.startswith("person")), taps(spec), C["fps"])
    true = [json.loads(l) for l in open(root / n / "events_gt.jsonl")]; true = [e for e in true if e["event"] == "line_cross" and e["direction"] == "in"]
    P = {}
    for e in true: P.setdefault(e["person"].replace("b", "a"), []).append(e)
    cand = sorted((abs(g[1] - e["t"]), i, j) for i, g in enumerate(got) for j, e in enumerate(true) if g[2] == "in" and g[0] == e["line"] and abs(g[1] - e["t"]) <= 1.5)
    ui, uj = {}, set()
    for _, i, j in cand:
        if i not in ui and j not in uj: ui[i] = j; uj.add(j)
    extra = {}
    for i, g in enumerate(got):
        if g[2] == "in" and i not in ui:
            j = min(range(len(true)), key=lambda j: (true[j]["line"] != g[0], abs(true[j]["t"] - g[1]))); q = true[j]["person"].replace("b", "a"); extra[q] = extra.get(q, 0) + 1
    seen = {true[j]["person"] for j in uj}
    hair = {x["id"]: x["body"].get("hair", "long01 (drawn)" if x["body"]["sex"] == "female" else "short (men)") for x in spec["people"]}
    rows = [{"scene": n, "pass": q, "follower_hair": hair.get(q.replace("a", "b"), "") if len(E) > 1 else "", "lane": E[0]["line"], "t": round(E[0]["t"], 2), "true": len(E), "counted": sum(e["person"] in seen for e in E) + extra.get(q, 0), "missed": "+".join(e["person"] for e in E if e["person"] not in seen), "extra": extra.get(q, 0)} for q, E in P.items()]
    return rows, sum(e["event"] == "mismatch" for e in ev), sum(g[2] == "back" for g in got), len(taps(spec))


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("root"); ap.add_argument("det"); ap.add_argument("tag"); ap.add_argument("scenes", nargs="+")
    ap.add_argument("--head-z", type=float, default=1.5); ap.add_argument("--set", nargs="*", default=[]); ap.add_argument("--csv"); a = ap.parse_args(); s = Settings()
    for kv in a.set: k, v = kv.split("="); setattr(s, k, type(getattr(s, k))(float(v)))
    R = []
    for n in a.scenes:
        r, alarms, back, tk = one(pathlib.Path(a.root), pathlib.Path(a.det), a.tag, n, s, a.head_z); R += r
        for x in r: x["counted"] != x["true"] and print("  wrong:", {k: v for k, v in x.items() if v not in ("", 0)})
        print(f"{n}: {tk} tickets, {sum(x['true'] for x in r)} people, counted {sum(x['counted'] for x in r)}, alarms {alarms}, wrong way {back}")
    p = [x for x in R if x["true"] > 1]; o = [x for x in R if x["true"] == 1]; ok = sum(x["counted"] == x["true"] and not x["extra"] for x in p)
    if p:
        print(f"{a.tag}: pairs right {ok} of {len(p)} ({100 * ok / len(p):.0f} %)")
        for h in sorted({x["follower_hair"] for x in p}):
            q = [x for x in p if x["follower_hair"] == h]; print(f"  follower {h}: {sum(x['counted'] == x['true'] and not x['extra'] for x in q)} of {len(q)}")
    if o: print(f"{a.tag}: normal passes with an extra person {sum(x['extra'] > 0 for x in o)} of {len(o)}, people missed {sum(x['counted'] == 0 for x in o)}")
    if a.csv:
        with open(a.csv, "w", newline="") as f: w = csv.DictWriter(f, R[0].keys()); w.writeheader(); w.writerows(R)
