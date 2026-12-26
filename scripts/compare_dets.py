#!/usr/bin/env python3
"""Do two detection logs of the same clip agree? python3 scripts/compare_dets.py REF.jsonl OTHER.jsonl [min score]"""
import json, sys
def iou(p, q):
    w = min(p[4], q[4]) - max(p[2], q[2]); h = min(p[5], q[5]) - max(p[3], q[3])
    i = max(w, 0) * max(h, 0); return i / ((p[4] - p[2]) * (p[5] - p[3]) + (q[4] - q[2]) * (q[5] - q[3]) - i + 1e-9)
A, B = ([json.loads(l) for l in open(p)] for p in sys.argv[1:3]); t = float(sys.argv[3]) if len(sys.argv) > 3 else 0.3
for n, x, y in (("ref in other", A, B), ("other in ref", B, A)):
    k = m = 0; e = []
    for a, b in zip(x, y):
        for d in a["d"]:
            if d[1] < t: continue
            k += 1; c = max((c for c in b["d"] if c[0] == d[0]), key=lambda c: iou(d, c), default=None)
            if c and iou(d, c) > 0.5: m += 1; e.append(abs(c[1] - d[1]))
    print(f"{n}: {m} of {k} boxes ({100 * m / max(k, 1):.1f} %), mean score difference {sum(e) / max(len(e), 1):.3f}")
