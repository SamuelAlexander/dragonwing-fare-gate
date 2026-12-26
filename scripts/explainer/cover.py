"""Photos for the covers (media/brand.json): the pair in lane 2 at the alert, from the AI-generated clip, with the app's own head boxes. CLIP_DIR as for film.py."""
import sys
from pathlib import Path
import numpy as np
from PIL import Image
sys.path.insert(0, str(Path(__file__).resolve().parent)); sys.path.insert(1, str(Path(__file__).resolve().parents[1]))
import film as M, fine as F


def pair(w, h, kf=90, cx=806, cy=318, tall=400):
    """tall: how many of the clip's 720 rows the crop shows."""
    if not M.ALL: M.load()
    cw = tall * w / h
    if cw > 900: cw = 900; tall = cw * h / w
    x0, y0 = min(max(cx - cw / 2, 0), M.SW - cw), min(max(cy - tall / 2, 0), M.SH - tall); z = w / cw
    im = Image.fromarray(M.scene(kf, red=float(kf >= M.HIT))).crop([round(2 * v) for v in (x0, y0, x0 + cw, y0 + tall)]).resize((w, h), Image.LANCZOS); o = F.Overlay(im, s=max(w, h) / 1100)
    for i in M.tracks(M.app(kf)):
        b = M.box(kf, i)
        if b is not None and b[0] > x0 and b[2] < x0 + cw: o.box(((b[0] - x0) * z, (b[1] - y0) * z, (b[2] - b[0]) * z, (b[3] - b[1]) * z))
    return o.render().convert("RGB")


if __name__ == "__main__":
    for k in (76, 80, 90, 94): pair(691, 720, k).save(f"{sys.argv[1]}/cover-{k}.png")
