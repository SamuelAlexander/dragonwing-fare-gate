#!/usr/bin/env python3
"""Lanes and simulated taps of a rendered scene as files for scripts/gate_app.py: OUT/SCENE.lanes.json, OUT/SCENE.taps.jsonl.

    uv run --with pyyaml scripts/scene_files.py RENDER_ROOT OUT SCENE [SCENE ...]
"""
import json, pathlib, sys
import yaml
from oracle import lanes
from score_synth import camera
from taps import taps
root, out = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2]); out.mkdir(parents=True, exist_ok=True)
for n in sys.argv[3:]:
    spec = yaml.safe_load((pathlib.Path(__file__).resolve().parents[1] / f"specs/{n}.yaml").read_text()); C = json.loads((root / n / "projection.json").read_text())["camera"]
    (out / f"{n}.lanes.json").write_text(json.dumps({"lanes": lanes(spec, camera(C), 1.5, 640 / C["size"][0])}))
    (out / f"{n}.taps.jsonl").write_text("".join(json.dumps(r) + "\n" for r in taps(spec)))
