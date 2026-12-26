#!/usr/bin/env python3
"""Cut the gate area out of the Juelich overhead runs and write the true crossings.

    uv run --with numpy scripts/juelich_prep.py RUN [RUN ...]

Input: ~/Datasets/fare-gate/juelich-2022-luggage (Geoerg et al., DOI 10.34735/ped.2022.3, CC BY 4.0).
Output, per run, in ~/Datasets/fare-gate/real/: RUN.mp4 (640 x 640, every second frame, 14.985 fps) and
RUN.json (each person's crossing of the middle of the gap, and head positions by clip frame).
"""
import json, pathlib, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
import numpy as np

SRC = pathlib.Path.home() / "Datasets/fare-gate/juelich-2022-luggage"
OUT = pathlib.Path.home() / "Datasets/fare-gate/real"
CROP = (1080, 1080, 1400, 0)     # w, h, x, y in the 3840 x 2160 picture
STEP = 2
LINE_X = 0.25                    # m along the walk; the gap's walls start at 0


def truth(run):
    a = np.array([[float(v) for v in l.split()[:5]] for l in open(SRC / f"txt/{run}.txt")
                  if l.strip() and l[0] != "#"])
    cross, heads = [], {}
    for pid in np.unique(a[:, 0]):
        t = a[a[:, 0] == pid]; t = t[np.argsort(t[:, 1])]
        for r in t[t[:, 1] % STEP == 0]:
            if r[2] > -2.0:
                heads.setdefault(int(r[1]) // STEP, []).append([int(pid), *map(float, r[2:5].round(3))])
        up = np.where((t[:-1, 2] < LINE_X) & (t[1:, 2] >= LINE_X))[0]
        if len(up):
            i = up[0] + 1
            cross.append({"id": int(pid), "frame": float(t[i, 1]) / STEP, "y": round(float(t[i, 3]), 3),
                          "z": float(t[i, 4])})
    cross.sort(key=lambda c: c["frame"])
    # distance between heads when the later one crosses, for each pair of neighbours in time
    pos = {(int(r[0]), int(r[1])): r[2:4] for r in a}
    for p, q in zip(cross, cross[1:]):
        f = int(q["frame"] * STEP)
        if (p["id"], f) in pos:
            q["gap_m"] = round(float(np.hypot(*(pos[(p["id"], f)] - pos[(q["id"], f)]))), 3)
    return {"run": run, "line_x": LINE_X, "step": STEP, "crossings": cross, "heads": heads}


def one(run):
    w, h, x, y = CROP
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-hwaccel", "videotoolbox", "-i", str(SRC / f"top1/{run}.mp4"), "-an",
                    "-vf", f"select='not(mod(n\\,{STEP}))',crop={w}:{h}:{x}:{y},scale=640:640:flags=area",
                    "-fps_mode", "vfr", "-c:v", "libx264", "-crf", "14", "-preset", "veryfast",
                    "-pix_fmt", "yuv420p", str(OUT / f"{run}.mp4")], check=True)
    t = truth(run)
    (OUT / f"{run}.json").write_text(json.dumps(t))
    close = [c for c in t["crossings"] if c.get("gap_m", 9) <= 0.6]
    return f"{run}: {len(t['crossings'])} crossings, {len(close)} pairs with heads 0.6 m apart or less"


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(3) as ex:
        for r in ex.map(one, sys.argv[1:]):
            print(r, flush=True)
