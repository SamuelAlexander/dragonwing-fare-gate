#!/usr/bin/env python3
"""Are the missed followers told apart by hair or by dark clothes? One row a follower; needs no new run.

    uv run --with numpy --with opencv-python-headless scripts/hair_clothes.py RENDER_ROOT DET_DIR SCORE.csv [SCORE.csv ...] --csv OUT.csv

Outfit and top color come from the scene's plan. Brightness (0 to 255, median) is measured in the clip inside the person's own mask, over the 12 frames up to
the true crossing: hair = the top 15 % of the person's height, back = 30 to 50 % (long hair can hang into it). seen = in how many of those 12 frames the app
found a head (0.35 or more) in the top quarter of the person. alert = alerts the app raised on the board in that lane, 0.2 s before to 1.5 s after the crossing.
"""
import argparse, csv, json, pathlib
import cv2, numpy as np
ap = argparse.ArgumentParser(); ap.add_argument("root", type=pathlib.Path); ap.add_argument("det", type=pathlib.Path); ap.add_argument("scores", nargs="+"); ap.add_argument("--app", type=pathlib.Path, default=pathlib.Path.home() / "Datasets/fare-gate/synth/app"); ap.add_argument("--csv", required=True); a = ap.parse_args()
out = []
for sc in a.scores:
    R = [r for r in csv.DictReader(open(sc)) if r["true"] == "2"]
    for n in sorted({r["scene"] for r in R}):
        d = a.root / n; P = {p["id"]: p for p in json.loads((d / "plan.json").read_text())["people"]}
        T = {e["person"]: e["t"] for e in map(json.loads, open(d / "events_gt.jsonl")) if e["event"] == "line_cross"}
        D = {r["f"]: r["d"] for r in map(json.loads, open(a.det / f"{n}.heads_imsdk.jsonl"))}
        A = [e for e in map(json.loads, open(a.app / n / "events.jsonl")) if e["event"] == "mismatch"]      # the alerts the app raised on the board
        cap = cv2.VideoCapture(str(d / "clip.mp4")); F = []
        while (g := cap.read())[0]: F.append(cv2.cvtColor(g[1], cv2.COLOR_BGR2GRAY))
        M = {}
        for r in (r for r in R if r["scene"] == n):
            b = r["pass"].replace("a", "b"); p = P[b]; end = round(T[b] * 12); hair, back, seen = [], [], 0; rgb = np.array([round(c * 255) if c in (0.0, 1.0) else 188 for c in p["mask_rgb"]])   # as in synth.py decode_masks
            for f in range(end - 11, end + 1):
                if f not in M: M[f] = cv2.imread(str(d / "masks" / f"{f + 1:04d}.png"))[:, :, ::-1].astype(int)
                m = np.abs(M[f] - rgb).max(2) < 40; ys, xs = np.nonzero(m)
                if len(ys) < 200: continue
                y0, h = ys.min(), ys.max() - ys.min() + 1; x0, x1 = xs[ys < y0 + h * .25].min(), xs[ys < y0 + h * .25].max()
                hair += list(F[f][ys[ys < y0 + .15 * h], xs[ys < y0 + .15 * h]]); k = (ys > y0 + .3 * h) & (ys < y0 + .5 * h); back += list(F[f][ys[k], xs[k]])
                s = 960 / 640; seen += any(q[0] == "head" and q[1] >= .35 and x0 <= (q[2] + q[4]) / 2 * s <= x1 and y0 - 5 <= (q[3] + q[5]) / 2 * s <= y0 + .25 * h for q in D.get(f, []))
            out.append({"scene": n, "follower": b, "hair": r["follower_hair"], "outfit": p["body"]["clothes"][0], "top_rgb": " ".join(f"{v:.2f}" for v in p["body"].get("top_rgb", [])), "hair_px": round(float(np.median(hair))) if hair else "", "back_px": round(float(np.median(back))) if back else "", "seen_of_12": seen, "caught": int(r["counted"] == "2"), "alert": sum(e["lane"] == r["lane"] and -0.2 <= e["t"] - T[b] <= 1.5 for e in A)})
with open(a.csv, "w", newline="") as f: w = csv.DictWriter(f, out[0].keys()); w.writeheader(); w.writerows(out)
for sc in ("pairs", "long"):
    print(f"{sc}: hair, passes, caught, alerts")
    for h in sorted({r["hair"] for r in out if r["scene"].startswith(sc)}): q = [r for r in out if r["scene"].startswith(sc) and r["hair"] == h]; print(f"  {h:12} {len(q):3} {sum(r['caught'] for r in q):3} {sum(r['alert'] for r in q):3}")
print("followers with long loose hair, darkest back first:")
for r in sorted((r for r in out if r["hair"] == "long01"), key=lambda r: r["back_px"]): print(f"  {r['scene']:8} {r['follower']} {r['outfit']:24} top {r['top_rgb']:15} hair {r['hair_px']:>3} back {r['back_px']:>3} seen {r['seen_of_12']:>2} of 12 {'caught' if r['caught'] else 'MISSED'}")
print("the other women, darkest back first:")
for r in sorted((r for r in out if r["hair"] not in ("long01", "short (men)")), key=lambda r: r["back_px"]): print(f"  {r['scene']:8} {r['follower']} {r['hair']:10} {r['outfit']:24} top {r['top_rgb']:15} hair {r['hair_px']:>3} back {r['back_px']:>3} seen {r['seen_of_12']:>2} of 12 {'caught' if r['caught'] else 'MISSED'}")
m = [r for r in out if r["hair"] == "short (men)" and r["scene"].startswith("pairs")]; d = [r for r in m if r["back_px"] <= 45]
print(f"men: {len(m)}, back 45 or darker {len(d)}, caught {sum(r['caught'] for r in d)}, seen {sorted(r['seen_of_12'] for r in d)}; the others seen {sorted(r['seen_of_12'] for r in m if r not in d)}")
