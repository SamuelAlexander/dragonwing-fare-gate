#!/usr/bin/env python3
"""Counter settings against tuning scenes: how much does the score move? Tuning scenes only, never a test scene.

    uv run --with pyyaml --with numpy scripts/sweep_counter.py RENDER_ROOT DET_DIR TAG SCENE [SCENE ...]
Each cell: passes right / passes, x extra heads counted, b heads counted walking back.
"""
import itertools, pathlib, sys
from score_app import one
from app.counter import Settings
root, det, tag, scenes = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2]), sys.argv[3], sys.argv[4:]
if any(n[:5] in ("pairs", "long-", "norma") and n != "pairs-a" for n in scenes): raise SystemExit("test scenes stay closed")
print("enter reach lost min_hits coast | " + " | ".join(scenes))
for en, re, lo, mh, co in itertools.product((.25, .35), (.7, .9, 1.1), (6,), (3, 4), (0, 6, 9, 12)):
    o = []
    for n in scenes:
        r, _, back, _ = one(root, det, tag, n, Settings(enter=en, reach=re, lost=lo, min_hits=mh, coast=co), 1.5)
        o.append(f"{sum(x['counted'] == x['true'] and not x['extra'] for x in r)}/{len(r)} x{sum(x['extra'] for x in r)} b{back}")
    print(en, re, lo, mh, co, "|", " | ".join(o))
