#!/usr/bin/env python3
"""The same follower in pairs-X and long-X: is hair the only thing that differs, and what does it change? Reads results/test/hair-clothes.csv.

    python3 scripts/hair_twins.py RENDER_ROOT
"""
import csv, json, pathlib, statistics as st, sys
root = pathlib.Path(sys.argv[1]); R = {(r["scene"], r["follower"]): r for r in csv.DictReader(open(pathlib.Path(__file__).resolve().parents[1] / "results/test/hair-clothes.csv"))}
LIGHT = {"0.75 0.75 0.72", "0.38 0.38 0.38", "0.28 0.42 0.62", "0.47 0.38 0.26"}       # white, light grey, light blue, beige; the other six tops are dark
plan = lambda n: {p["id"]: p for p in json.loads((root / n / "plan.json").read_text())["people"]}
W = []
for x in "bcdefg":
    A, B = plan(f"pairs-{x}"), plan(f"long-{x}")
    for i in A:
        if i[0] != "b" or R[(f"pairs-{x}", i)]["hair"] == "short (men)": continue
        a, b = A[i], B[i]; diff = [k for k in a["body"] if k != "hair" and a["body"][k] != b["body"].get(k)] + (["track"] if a["track"] != b["track"] else [])
        lead = [k for k in A["a" + i[1:]]["body"] if A["a" + i[1:]]["body"][k] != B["a" + i[1:]]["body"].get(k)]; W.append((x, i, R[(f"pairs-{x}", i)], R[(f"long-{x}", i)], diff, lead))
print(f"{len(W)} women walk in both sets. Differences besides hair, follower: {[w[4] for w in W if w[4]] or 'none'}; leader: {[w[5] for w in W if w[5]] or 'none'}")
C = [w for w in W if w[2]["hair"] != "long01"]; print(f"{len(C)} have a bob, ponytail or braid in pairs and long loose hair in long. Seen, of 12 frames before the line; caught:")
for x, i, p, l, *_ in sorted(C, key=lambda w: int(w[3]["seen_of_12"])): print(f"  {x} {i} {'light' if p['top_rgb'] in LIGHT else 'dark '} top  {p['hair']:10} {p['seen_of_12']:>2} {p['caught']}   long {l['seen_of_12']:>2} {l['caught']}")
print(f"  caught {sum(int(w[2]['caught']) for w in C)} against {sum(int(w[3]['caught']) for w in C)}; median seen {st.median(int(w[2]['seen_of_12']) for w in C)} against {st.median(int(w[3]['seen_of_12']) for w in C)}; seen less with long hair {sum(int(w[3]['seen_of_12']) < int(w[2]['seen_of_12']) for w in C)}")
for t, f in (("dark", lambda r: r["top_rgb"] not in LIGHT), ("light", lambda r: r["top_rgb"] in LIGHT)):
    q = [w[3] for w in W if f(w[3])]; o = [w[2] for w in C if f(w[2])]
    print(f"{t} top, long hair (long set): {len(q)} women, missed {sum(r['caught'] == '0' for r in q)}, median seen {st.median(int(r['seen_of_12']) for r in q)}, back in the picture {min(int(r['back_px']) for r in q)} to {max(int(r['back_px']) for r in q)}; the same tops, other hair: {len(o)}, missed {sum(r['caught'] == '0' for r in o)}, median seen {st.median(int(r['seen_of_12']) for r in o)}, back {min(int(r['back_px']) for r in o)} to {max(int(r['back_px']) for r in o)}")
h = [int(r["hair_px"]) for r in R.values()]; print(f"hair brightness, all 108 followers: {min(h)} to {max(h)} of 255; women {min(int(r['hair_px']) for r in R.values() if 'men' not in r['hair'])} to {max(int(r['hair_px']) for r in R.values() if 'men' not in r['hair'])}")
print("both sets long, seen and caught:", [(x + i, p["seen_of_12"], p["caught"], l["seen_of_12"], l["caught"]) for x, i, p, l, *_ in W if p["hair"] == "long01"])
