#!/usr/bin/env python3
"""One frame of a real overhead run: the heads the model found (blue) and the true heads it missed (red rings). For reports, with the credit on it.

    uv run --with numpy --with opencv-python-headless --with pillow --with fonttools scripts/real_picture.py RUN OUT.jpg [FRAME]    (without FRAME: the frame with the most missed heads)
"""
import json, os, pathlib, sys
import cv2, numpy as np
from PIL import Image, ImageDraw
sys.path.insert(0, os.path.expanduser("~/Projects/studio/brand"))
import fine as F, tokens as T, typo as Y
R = pathlib.Path.home() / "Datasets/fare-gate/real"; run, out = sys.argv[1:3]
H = np.array(json.loads((pathlib.Path(__file__).resolve().parents[1] / "results/geometry/juelich.json").read_text())["H"]); G = json.loads((R / f"{run}.json").read_text())["heads"]
D = {d["f"]: [b[2:] for b in d["d"] if b[0] == "head" and b[1] >= 0.35] for d in map(json.loads, open(R / f"det/{run}.heads_npu.jsonl"))}


def split(f):
    t = np.array([(x, y, 1) for _, x, y, z in G.get(str(f), []) if -1.2 < x < 1.0 and abs(y) < 1.0]).reshape(-1, 3) @ H.T; t = t[:, :2] / t[:, 2:]
    c = np.array([((b[0] + b[2]) / 2, (b[1] + b[3]) / 2) for b in D[f]]).reshape(-1, 2); used, miss = set(), []
    for p in t:
        d = sorted((np.hypot(*(p - q)), i) for i, q in enumerate(c) if i not in used); (used.add(d[0][1]) if d and d[0][0] < 45 else miss.append(p))
    return len(t), miss


f = int(sys.argv[3]) if len(sys.argv) > 3 else max(D, key=lambda f: len(split(f)[1]) if str(f) in G else -1); n, miss = split(f)
v = cv2.VideoCapture(str(R / f"{run}.mp4")); v.set(1, f); ok, im = v.read(); k = 1080 / 640
o = F.Overlay(Image.fromarray(im[..., ::-1]).resize((1080, 1080), Image.LANCZOS), s=0.9)
for b in D[f]: o.box((b[0] * k, b[1] * k, (b[2] - b[0]) * k, (b[3] - b[1]) * k))
im = o.render(); d = ImageDraw.Draw(im)
for x, y in miss: d.ellipse((x * k - 46, y * k - 46, x * k + 46, y * k + 46), outline=T.ALERT, width=6)
for y, s in ((1000, f"{n} heads near the gate, {len(miss)} not found (red){'' if len(sys.argv) > 3 else '. The worst frame of this run'}"), (1044, "Volunteers. Geoerg et al., Forschungszentrum Jülich, DOI 10.34735/ped.2022.3, CC BY 4.0")):
    d.rectangle((0, y - 34, 1080, y + 36), fill=T.INK); Y.put(d, (24, y + 6), s, "SemiBold", 30 if y < 1040 else 21, T.TEXT)
im.convert("RGB").save(out, quality=90); print(run, "frame", f, n, "heads,", len(miss), "missed")
