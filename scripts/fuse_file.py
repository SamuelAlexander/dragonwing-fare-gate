#!/usr/bin/env python3
"""fuse_file.py IN.jsonl OUT.jsonl [--extra BODY.jsonl] [--set body=0.5 ...]: app/fuse.py over a saved detection file."""
import argparse, json, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from app.fuse import heads
ap = argparse.ArgumentParser(); ap.add_argument("src"); ap.add_argument("dst"); ap.add_argument("--extra"); ap.add_argument("--set", nargs="*", default=[]); a = ap.parse_args()
kw = {k: float(v) for k, v in (x.split("=") for x in a.set)}; E = {r["f"]: r["d"] for r in map(json.loads, open(a.extra))} if a.extra else {}
with open(a.dst, "w") as o:
    for r in map(json.loads, open(a.src)): o.write(json.dumps({"f": r["f"], "d": [["head", *h] for h in heads(r["d"], extra=E.get(r["f"], ()), **kw)]}) + "\n")
