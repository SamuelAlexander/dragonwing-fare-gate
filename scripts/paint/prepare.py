#!/usr/bin/env python3
"""A 16:9 clip of the lifelike scene -> what the app gets: its middle square at 12 frames a second, the lanes and the simulated taps.

    uv run --with numpy --with pyyaml scripts/paint/prepare.py CLIP.mp4 TRUTH.json OUT_DIR [--taps "lane1:0.31,lane2:2.2,..."]

Lanes: each lane's line at head height (1.5 m), projected with the layout's camera, as in every test scene (scripts/scene_files.py).
Taps: SIMULATED. From the layout's script, or --taps with the times read by eye off the clip itself (hand on the reader).
Writes clip.mp4 (720 x 720, BT.709, limited range), lanes.json, taps.jsonl.
"""
import argparse, json, pathlib, subprocess, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1])); sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from oracle import lanes
from score_synth import camera
ap = argparse.ArgumentParser(); ap.add_argument("clip"); ap.add_argument("truth"); ap.add_argument("out"); ap.add_argument("--taps"); a = ap.parse_args()
T = json.loads(pathlib.Path(a.truth).read_text()); W, H = T["size"]; out = pathlib.Path(a.out); out.mkdir(parents=True, exist_ok=True)
to = camera(dict(pos=[0, -1.9, 3.2], look_at=[0, 0, 1.6], lens_mm=T["camera"]["lens"], sensor_mm=T["camera"]["sensor"], size=[W, H])); left = (W - H) / 2
crop = lambda q: (to(q)[0] - left, to(q)[1])
spec = {"lines": [{"name": n, "a": [x - .45, 0], "b": [x + .45, 0], "in_dir": "up"} for n, x in (("lane1", -.6), ("lane2", .6))]}
(out / "lanes.json").write_text(json.dumps({"lanes": lanes(spec, crop, 1.5, 640 / H)}))
taps = [dict(t=float(v.split(":")[1]), lane=v.split(":")[0]) for v in a.taps.split(",")] if a.taps else [dict(t=e["t"], lane=e["lane"]) for e in T["events"] if e["name"] == "tap"]
(out / "taps.jsonl").write_text("".join(json.dumps(r) + "\n" for r in sorted(taps, key=lambda r: r["t"])))
subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", a.clip, "-an", "-vf", "select='not(mod(n,2))',setpts=N/12/TB,crop=ih:ih,scale=iw:ih:out_color_matrix=bt709:out_range=tv,format=yuv420p,setparams=range=tv:color_primaries=bt709:color_trc=bt709:colorspace=bt709", "-r", "12", "-frames:v", str(len(T["frames"]) // 2),
                "-c:v", "libx264", "-profile:v", "high", "-crf", "12", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-color_range", "tv", str(out / "clip.mp4")], check=True)
