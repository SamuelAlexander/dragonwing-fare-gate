#!/usr/bin/env python3
"""Perfect heads on the scripted paths, through the counter and the ticket rules. Tests our geometry and rules, no model and no picture.

    uv run --with pyyaml scripts/oracle.py PLAN_ROOT SPEC [SPEC ...] [--hide]     (PLAN_ROOT/SPEC/plan.json from synth.py --plan-only)

--hide drops a head whose box is more than half covered by a nearer head. Head: 0.26 m wide, its middle 0.10 m below the top and 0.10 m
ahead of the foot point (a walker leans forward; both fitted to the median offset of the detected heads in three views, 24 Dec 2026).
"""
import argparse, json, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1])); sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import yaml
from app.replay import App, replay
from score_synth import camera
from taps import taps
ROOT = pathlib.Path(__file__).resolve().parents[1]; DIRS = {"down": (0, 1), "up": (0, -1)}


def lanes(spec, to, z=1.5, k=1.0):
    out = []
    for l in spec["lines"]:
        a, b = (to([*l[e], z]) for e in "ab"); m = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2); d = DIRS[l["in_dir"]]
        out.append({"name": l["name"], "line": [[v * k for v in a], [v * k for v in b]], "out": [(m[0] + d[0] * 50) * k, (m[1] + d[1] * 50) * k]})
    return out


def heads(plan, to, f, hide):
    c = plan["camera"]["pos"]; H = []
    for p in plan["people"]:
        t = p["track"]
        if not t["visible"][f]: continue
        q = (t["x"][f], t["y"][f] + 0.10, p["body"]["stature_cm"] / 100 - 0.10); x, y = to(q); r = abs(to((q[0] + 0.13, q[1], q[2]))[0] - x)
        H.append((sum((q[i] - c[i]) ** 2 for i in range(3)), (0.9, x - r, y - 1.3 * r, x + r, y + 1.3 * r)))
    out = []
    for _, h in sorted(H):
        cover = max((max(0, min(h[3], o[3]) - max(h[1], o[1])) * max(0, min(h[4], o[4]) - max(h[2], o[2])) for o in out), default=0) / ((h[3] - h[1]) * (h[4] - h[2]))
        if h[1] < plan["size"][0] and h[3] > 0 and h[2] < plan["size"][1] and h[4] > 0 and not (hide and cover > 0.5): out.append(h)
    return out


def truth(spec):
    """Passes per lane: a pair (a, b) is one pass with one ticket, everyone else is a pass of their own."""
    return {"pairs": sum(p["id"][0] == "b" for p in spec["people"]), "people": len(spec["people"]), "tickets": len(taps(spec))}


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("root"); ap.add_argument("specs", nargs="+"); ap.add_argument("--hide", action="store_true"); a = ap.parse_args()
    for n in a.specs:
        spec = yaml.safe_load((ROOT / f"specs/{n}.yaml").read_text()); plan = json.loads((pathlib.Path(a.root) / n / "plan.json").read_text())
        to = camera({"sensor_mm": 36, **plan["camera"], "size": plan["size"]}); T = truth(spec); app = App(lanes(spec, to))
        ev = replay(app, ((f, heads(plan, to, f, a.hide)) for f in range(plan["frames"])), taps(spec), plan["fps"])
        P = [e for e in ev if e["event"] == "pass"]; h = app.gates.table()
        print(f"{n}: true {T['tickets']} tickets, {T['people']} people, {T['pairs']} without a ticket | counted {sum(r['people'] for r in h)} people, "
              f"{sum(r['extra'] for r in h)} without a ticket, wrong way {sum(r['wrong_way'] for r in h)}, passes " + " ".join(f"{e['tickets']}:{e['people']}" for e in P))
