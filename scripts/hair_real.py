#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# dependencies = ["onnxruntime", "numpy", "opencv-python-headless"]
# ///
"""Real people walking away from a high camera: is the head found, by hairstyle? P-DESTRE drone video (volunteers, CC BY-NC-SA 4.0), internal test.

    uv run scripts/hair_real.py ROOT CLIP [CLIP ...] --out OUT.csv [--sheet DIR] [--per 12]

ROOT has videos/CLIP.MP4 and annotation/CLIP.txt. A person counts as walking away when their feet move up the picture by over half
their own height. Up to --per frames a person, evenly spread, box at least 100 px tall. The picture is cut to a square three box
heights wide around them and scaled to 640, so a head is about as large as at our gate. Found: a head of score 0.35 or more with its
center in the top 40 % of the box. Every result is one share per person, so a person seen for long does not weigh more.
"""
import argparse, collections, csv, pathlib, sys
import cv2, numpy as np
HAIR = {0: "short", 1: "short", 2: "medium", 3: "long", 4: "ponytail"}; COLOR = {0: "dark", 1: "dark", 2: "light", 3: "red", 4: "light"}


def tracks(path, per):
    T = collections.defaultdict(list)
    for r in csv.reader(open(path)):
        if len(r) > 24: T[r[1]].append((int(r[0]), *map(float, r[2:6]), int(r[16]), int(r[15]), int(r[20])))
    for i, t in T.items():
        t.sort(); h = np.mean([x[4] for x in t]); feet = [x[2] + x[4] for x in t]
        if feet[-1] - feet[0] > -0.5 * h: continue
        hair = collections.Counter(x[5] for x in t).most_common(1)[0][0]; col = collections.Counter(x[6] for x in t).most_common(1)[0][0]; hat = any(x[7] == 0 for x in t)
        ok = [x for x in t if x[4] >= 100 and x[1] >= 0 and x[2] >= 0]
        if hair in HAIR and ok: yield i, HAIR[hair], COLOR.get(col, "?"), hat, [ok[k] for k in sorted(set(np.linspace(0, len(ok) - 1, per).astype(int)))]


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("root"); ap.add_argument("clips", nargs="+"); ap.add_argument("--out", required=True); ap.add_argument("--sheet"); ap.add_argument("--per", type=int, default=12); a = ap.parse_args()
    sys.argv = ["detect.py", "--model", "heads", "--out", "/tmp", "x"]; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
    import detect, onnxruntime as ort
    detect.a = argparse.Namespace(npu=False); m = detect.Heads(2); so = ort.SessionOptions(); so.log_severity_level = 3
    s = ort.InferenceSession(str(detect.W["heads"]), so, providers=["CoreMLExecutionProvider", "CPUExecutionProvider"]); m.run = lambda b: s.run(None, {"input": b.transpose(2, 0, 1)[None].astype(np.float32)})[0]
    rows, tiles = [], collections.defaultdict(list)
    for c in a.clips:
        want = collections.defaultdict(list); info = {}
        for i, hair, col, hat, fr in tracks(pathlib.Path(a.root) / f"annotation/{c}.txt", a.per):
            info[i] = [hair, col, hat, []]
            for x in fr: want[x[0]].append((i, x))
        v = cv2.VideoCapture(str(pathlib.Path(a.root) / f"videos/{c}.MP4")); f = 0; last = max(want, default=0)
        while f < last:
            f += 1                                           # label frames count from 1
            if not v.grab(): break
            if f not in want: continue
            im = v.retrieve()[1]
            for i, x in want[f]:
                _, bx, by, bw, bh, *_ = x; S = int(3 * bh); cx, cy = bx + bw / 2, by + bh / 2; x0, y0 = int(cx - S / 2), int(cy - S / 2)
                P = cv2.copyMakeBorder(im[max(y0, 0):y0 + S, max(x0, 0):x0 + S], max(-y0, 0), max(y0 + S - im.shape[0], 0), max(-x0, 0), max(x0 + S - im.shape[1], 0), cv2.BORDER_CONSTANT)
                P = cv2.resize(P, (640, 640), interpolation=cv2.INTER_AREA); k = 640 / S; B = ((bx - x0) * k, (by - y0) * k, (bx + bw - x0) * k, (by + bh - y0) * k)
                hd = [d for d in m(P) if d[0] == "head" and B[0] - 8 <= (d[2] + d[4]) / 2 <= B[2] + 8 and B[1] - 8 <= (d[3] + d[5]) / 2 <= B[1] + 0.4 * (B[3] - B[1])]
                p = max((d[1] for d in hd), default=0.0); info[i][3].append((p, bh / bw))
                if a.sheet and len(info[i][3]) == a.per // 2:
                    for d in hd: cv2.rectangle(P, (int(d[2]), int(d[3])), (int(d[4]), int(d[5])), (60, 220, 60) if d[1] >= .35 else (60, 60, 240), 2)
                    t = P[180:460, 180:460].copy(); cv2.putText(t, f"{p:.2f}", (6, 22), 0, .7, (255, 255, 255), 2); tiles[info[i][0]].append(t)
        for i, (hair, col, hat, r) in info.items():
            if r: rows.append({"clip": c, "person": i, "hair": hair, "color": col, "hat": int(hat), "frames": len(r), "found": round(np.mean([p >= .35 for p, _ in r]), 3), "box_shape": round(np.mean([q for _, q in r]), 2)})
    with open(a.out, "w", newline="") as o: w = csv.DictWriter(o, rows[0].keys()); w.writeheader(); w.writerows(rows)
    if a.sheet:
        for h, t in tiles.items():
            t = t[:24]; t += [np.zeros_like(t[0])] * (-len(t) % 8); cv2.imwrite(f"{a.sheet}/hair-{h}.jpg", np.vstack([np.hstack(t[i:i + 8]) for i in range(0, len(t), 8)]))
    for h in ("short", "medium", "ponytail", "long"):
        r = [x["found"] for x in rows if x["hair"] == h and not x["hat"]]
        if r: print(f"{h}: {len(r)} people, head found in {100 * np.mean(r):.0f} % of frames (mean over people); under half the frames: {sum(x < .5 for x in r)} people")
