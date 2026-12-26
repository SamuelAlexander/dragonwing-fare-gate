#!/usr/bin/env python3
"""SCENE-zone.lanes.json: the lanes of a rendered scene plus a staff-only zone on the floor behind one lane, lifted to head height (1.5 m).

    uv run --with pyyaml scripts/zone_file.py RENDER_ROOT OUT SCENE LANE Y0 Y1      (the zone is as wide as the lane, from Y0 to Y1 m)
"""
import json, pathlib, sys
import yaml
from oracle import lanes
from score_synth import camera
root, out, n, lane, y0, y1 = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2]), *sys.argv[3:5], float(sys.argv[5]), float(sys.argv[6])
spec = yaml.safe_load((pathlib.Path(__file__).resolve().parents[1] / f"specs/{n}.yaml").read_text()); C = json.loads((root / n / "projection.json").read_text())["camera"]
to = camera(C); k = 640 / C["size"][0]; l = next(x for x in spec["lines"] if x["name"] == lane); x0, x1 = l["a"][0], l["b"][0]
poly = [[round(v * k, 1) for v in to((x, y, 1.5))] for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))]
(out / f"{n}-zone.lanes.json").write_text(json.dumps({"lanes": lanes(spec, to, 1.5, k), "zones": [{"name": "Staff only", "poly": poly}]})); print(poly)
