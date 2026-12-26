#!/usr/bin/env python3
"""Do the app's head boxes in the video sit on heads? Every box on every picture of the shots that show boxes, against the renderer's person masks.

    uv run --with pillow --with numpy scripts/film_boxes.py SCENE_DIR APP_DIR > results/film-boxes.log

SCENE_DIR: frames 24 a second, masks/ and projection.json. APP_DIR: heads.jsonl of the app's run at 12 a second, so each run frame is drawn on two pictures.
A box sits on a head when, for the nearest person, the head's middle is within 0.3 box widths of the box's middle and the top of the head within 0.35 box heights of the box's top.
The scene is staged for the video. This is no test result and says nothing about heads without a box.
"""
import json, pathlib, sys
import numpy as np
from PIL import Image
scene, app = map(pathlib.Path, sys.argv[1:3]); FIRST, LAST = 55, 237      # scene 2.3 to 9.9 s: what the first and second shot show, until the figures have faded in
people = {k: np.array([c * 255 if c in (0, 1) else 188 for c in v["mask_rgb"]]) for k, v in json.loads((scene / "projection.json").read_text())["people"].items()}
masks = sorted((scene / "masks").iterdir()); n = off = 0; pictures = set()
for r in map(json.loads, open(app / "heads.jsonl")):
    boxes = [d[1:] for d in r["d"] if d[0] == "head" and d[1] >= .35]      # .35: what film.py draws
    for f in (2 * r["f"], 2 * r["f"] + 1):
        if not boxes or not FIRST <= f <= LAST: continue
        m = np.array(Image.open(masks[f]).convert("RGB")).astype(int); h, w = m.shape[:2]; k = w / 640; pad = (h - w) // 2; seen = []; pictures.add(f)
        for c in people.values():
            ys, xs = np.where(np.abs(m - c).max(2) < 12)
            if len(ys) > 60 * k: seen.append((ys.min(), ys, xs))
        for p, x1, y1, x2, y2 in boxes:
            bw, bh, cx, top = (x2 - x1) * k, (y2 - y1) * k, (x1 + x2) / 2 * k, y1 * k + pad; n += 1
            dx, dy = min((((np.median(xs[ys < t + bh * .6]) - cx) / bw, (t - top) / bh) for t, ys, xs in seen), key=lambda d: abs(d[0]) + abs(d[1]))
            if abs(dx) > .3 or abs(dy) > .35: off += 1; print(f"picture {f}, {f / 24:.2f} s: score {p:.2f}, box {x1:.0f},{y1:.0f},{x2:.0f},{y2:.0f}, off by {dx:+.2f} widths, {dy:+.2f} heights")
print(f"{n - off} of {n} boxes on {len(pictures)} pictures sit on a head; {off} don't")
