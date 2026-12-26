#!/usr/bin/env python3
"""In which frames did the app find both heads of a pair? Two or more heads (0.15 or more, what the counter can follow) in one part of the picture.

    python3 scripts/two_heads.py DET_DIR X0 X1 FROM TO SCENE [SCENE ...]        X in detection pixels (640 wide), FROM and TO in frames
"""
import json, pathlib, sys
x0, x1, a, b = map(int, sys.argv[2:6])
for n in sys.argv[6:]:
    F = [r["f"] for r in map(json.loads, open(pathlib.Path(sys.argv[1]) / f"{n}.heads_imsdk.jsonl")) if a <= r["f"] <= b and sum(d[0] == "head" and d[1] >= .15 and x0 < (d[2] + d[4]) / 2 < x1 for d in r["d"]) > 1]
    print(f"{n}: both heads found in {len(F)} frames of {a} to {b}: {F}")
