#!/usr/bin/env python3
"""Do two detection files say the same? uv run --with numpy scripts/compare_heads.py A.jsonl B.jsonl [--from 0.35]: heads only, matched within half a head width."""
import json, sys
import numpy as np
lo = float(sys.argv[4]) if "--from" in sys.argv else 0.35
A, B = ({r["f"]: [b[1:] for b in r["d"] if b[0] == "head" and b[1] >= lo] for r in map(json.loads, open(p))} for p in sys.argv[1:3])
n = [0, 0, 0]; D, P = [], []
for f in sorted(set(A) | set(B)):
    u, v = A.get(f, []), list(B.get(f, []))
    for a in u:
        c = lambda b: ((b[1] + b[3]) / 2, (b[2] + b[4]) / 2); d = [np.hypot(c(a)[0] - c(b)[0], c(a)[1] - c(b)[1]) for b in v]
        if d and min(d) < .5 * (a[3] - a[1]): b = v.pop(int(np.argmin(d))); n[0] += 1; D.append(min(d)); P.append(abs(a[0] - b[0]))
        else: n[1] += 1
    n[2] += len(v)
print(f"frames {len(A)} and {len(B)}; heads in both {n[0]}, only in A {n[1]}, only in B {n[2]}; median center distance {np.median(D):.2f} px, median score difference {np.median(P):.3f}, largest {max(P):.2f}")
