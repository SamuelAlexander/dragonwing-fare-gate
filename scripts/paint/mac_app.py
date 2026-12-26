#!/usr/bin/env python3
"""The app on the Mac, for the layout check: the 8-bit head model on the CPU, then the same counter and ticket rules as on the board.

    uv run --with ai-edge-litert --with numpy --with opencv-python-headless scripts/paint/mac_app.py DIR [--truth TRUTH.json]

DIR: what prepare.py wrote. --truth also runs the counter on the layout's own exact heads, and says how many of them the model finds.
A stand-in for the board: writes DIR/mac/heads.jsonl and events.jsonl.
"""
import argparse, json, pathlib, sys
import cv2, numpy as np
R = pathlib.Path(__file__).resolve().parents[2]; sys.path[:0] = [str(R), str(R / "scripts")]
from app.heads import boxes, table
from app.replay import App, replay
from ai_edge_litert.interpreter import Interpreter
ap = argparse.ArgumentParser(); ap.add_argument("dir"); ap.add_argument("--truth"); a = ap.parse_args(); d = pathlib.Path(a.dir); FPS = 12
it = Interpreter(model_path=str(R / "models/heads_w8a8_6out.tflite"), num_threads=4); it.allocate_tensors(); I = it.get_input_details()[0]; O = it.get_output_details()


def run(bgr):
    x = bgr[None]; s, z = I["quantization"]
    if I["dtype"] == np.int8: x = (x.astype(np.int16) - 128).astype(np.int8)
    it.set_tensor(I["index"], x.astype(I["dtype"])); it.invoke(); T = []
    for o in O:
        v = it.get_tensor(o["index"]); q, zero = o["quantization"]; v = (v.astype(np.float32) - zero) * q if q else v
        T.append(v)
    T.sort(key=lambda v: (-v.shape[2], v.min() >= 0 and v.max() <= 1)); return boxes(table(T))        # app.heads wants the box map before the score map


lanes = json.loads((d / "lanes.json").read_text())["lanes"]; taps = [json.loads(l) for l in open(d / "taps.jsonl")]; F = []; cap = cv2.VideoCapture(str(d / "clip.mp4"))
while True:
    ok, im = cap.read()
    if not ok: break
    F.append(run(cv2.resize(im, (640, 640), interpolation=cv2.INTER_LINEAR)))
(d / "mac").mkdir(exist_ok=True); (d / "mac/heads.jsonl").write_text("".join(json.dumps({"f": f, "d": [[n, round(p, 3), *(round(c, 1) for c in b)] for n, p, *b in r]}) + "\n" for f, r in enumerate(F)))
heads = [(f, [tuple(b[1:]) for b in r if b[0] == "head"]) for f, r in enumerate(F)]


def show(name, frames):
    ev = replay(App(lanes), frames, taps, FPS); print(name)
    for e in ev: print(f"  {e['t']:6.2f} s  {e['lane']}  {e['event']:9s} {e.get('text')}")
    return ev


(d / "mac/events.jsonl").write_text("".join(json.dumps(e) + "\n" for e in show(f"8-bit model on the Mac, {len(F)} frames", heads)))
if a.truth:
    from score_synth import camera
    T = json.loads(pathlib.Path(a.truth).read_text()); W, H = T["size"]; to = camera(dict(pos=[0, -1.9, 3.2], look_at=[0, 0, 1.6], lens_mm=T["camera"]["lens"], sensor_mm=T["camera"]["sensor"], size=[W, H]))
    k = 640 / H; ex, n, hit, per = [], 0, 0, {}
    for f in range(len(F)):
        row = []
        for who in T["people"]:
            q = T["frames"][2 * f]["scene"][who]["head"]
            if q[1] < -1.55 or q[1] > 2.5: continue                       # behind the camera's lower edge, or far past the gates
            x, y = to(q); x2 = to([q[0] + .13, q[1], q[2]])[0]; r = abs(x2 - x); x -= (W - H) / 2
            if y > H - r or x < 0 or x > H: continue
            row.append((.9, (x - r) * k, (y - 1.3 * r) * k, (x + r) * k, (y + 1.3 * r) * k)); ok = any(p >= .35 and abs((b[0] + b[2]) / 2 - x * k) < r * k and abs((b[1] + b[3]) / 2 - y * k) < 1.3 * r * k for p, *b in heads[f][1])
            c = per.setdefault(who, [0, 0]); c[0] += ok; c[1] += 1
        ex.append((f, row))
    show("the layout's exact heads", ex); print("  heads the model finds (score 0.35 or more, from the picture's lower edge to 2.5 m past the line):", " ".join(f"{w} {a}/{b}" for w, (a, b) in per.items()))
