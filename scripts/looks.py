#!/usr/bin/env python3
"""Three looks for the hero frame, as stills, from the rendered look-test scene (synthetic).

    uv run --with pillow --with numpy --with fonttools --with opencv-python-headless scripts/looks.py STILL_DIR OUT_DIR
"""
import glob, json, os, pathlib, sys
import cv2, numpy as np
from PIL import Image, ImageDraw
sys.path.insert(0, os.path.expanduser("~/Projects/studio/brand"))
import fine as F, tokens as T, typo as Y

src, out = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2]); out.mkdir(parents=True, exist_ok=True)
img = Image.open(glob.glob(str(src / "still_*_frames.jpg"))[0]).convert("RGB"); W, H = img.size
M = np.array(Image.open(glob.glob(str(src / "still_*_masks.png"))[0]).convert("RGB"))
PRJ = json.loads((src / "projection.json").read_text())
MASK = {k: (np.abs(M.astype(int) - np.round(np.array(v["mask_rgb"]) * 255)).max(2) < 12) for k, v in {**PRJ["people"], **PRJ.get("objects", {})}.items()}
box = lambda m: (lambda y, x: (int(x.min()), int(y.min()), int(x.max()), int(y.max())))(*np.where(m))
LANES = [("c", 372, 1), ("ab", 716, 2), ("d", 1060, 1)]          # who, x of the lane on the far floor, people
RED, OKC = T.ALERT, T.OK


def text(d, xy, s, w, size, fill=T.TEXT, a="ms"): Y.put(d, xy, s, w, size, fill, anchor=a)


def outline(im, m, col, w):
    a = np.array(im); c, _ = cv2.findContours(cv2.GaussianBlur(m.astype(np.uint8) * 255, (0, 0), 2), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    c, _ = cv2.findContours((cv2.GaussianBlur(m.astype(np.uint8) * 255, (0, 0), 2.5) > 110).astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    cv2.drawContours(a, c, -1, T.INK, w + 3, cv2.LINE_AA); cv2.drawContours(a, c, -1, col, w, cv2.LINE_AA); return Image.fromarray(a)


def synth(d, x=28, y=None): text(d, (x, y or H - 30), "Synthetic scene", "SemiBold", 26, T.TEXT, "ls")


def ticket(d, x, y, w, h, fill):
    d.rounded_rectangle([x, y, x + w, y + h], 6, fill=fill); r = h * 0.16
    for cy in (y, y + h): d.ellipse([x + w * .68 - r, cy - r, x + w * .68 + r, cy + r], fill=BACK)


def person(d, x, y, h, fill):
    r = h * 0.19; d.ellipse([x - r, y, x + r, y + 2 * r], fill=fill)
    d.rounded_rectangle([x - h * .27, y + 2.3 * r, x + h * .27, y + h], h * .2, fill=fill); d.rectangle([x - h * .27, y + h * .75, x + h * .27, y + h], fill=fill)


# A. the camera picture, one count above each lane, only the wrong lane in red
def head(k):                                                     # the head, from the top of the person's mask
    x1, y1, x2, y2 = box(MASK[k]); y, x = np.where(MASK[k][y1:y1 + 74]); r = 46; return int(np.median(x)) - r, y1 - 8, 2 * r, 2 * r


o = F.Overlay(img)
for k in "acd": o.box(head(k))
o.box(head("b"), F.ALERT); im = o.render(); d = ImageDraw.Draw(im)
for who, x, n in LANES:
    bad = n > 1; w, h = (392, 222) if bad else (224, 122); y1 = 384 if bad else 372
    d.rectangle([x - w / 2, y1 - h, x + w / 2, y1], fill=T.ALERT_FILL if bad else T.INK, outline=RED if bad else None, width=3)
    if bad:
        text(d, (x, y1 - 142), "1 ticket", "Bold", 56); text(d, (x, y1 - 48), "2 people", "ExtraBold", 76)
    else:
        text(d, (x, y1 - 80), "1 ticket", "SemiBold", 34); text(d, (x, y1 - 30), "1 person", "SemiBold", 34)
synth(d); T.paste_bug(im); im.save(out / "look-a.jpg", quality=93)

# B. the wrong lane close up, two big counters beside it
S = 1080; x0, y0, s = 500, 455, 450
im = img
im = outline(im, MASK["a"], F.AZURE, 3); im = outline(im, MASK["b"], RED, 5)
crop = im.crop((x0 - 20, y0, x0 + 20 + 420, y0 + 575)).resize((864, 1080), Image.LANCZOS)
B = T.ground((W, H), "panel", seed=11) if hasattr(T, "ground") else Image.new("RGB", (W, H), T.PETROL)
B = B.convert("RGB"); B.paste(crop, (0, 0)); d = ImageDraw.Draw(B); cx = 864 + (W - 864) // 2
text(d, (cx, 200), "Tickets", "Bold", 64); text(d, (cx, 455), "1", "ExtraBold", 330)
d.line([cx - 200, 545, cx + 200, 545], fill=T.LINE, width=3)
text(d, (cx, 665), "People", "Bold", 64, RED); text(d, (cx, 925), "2", "ExtraBold", 330, RED)
synth(d); T.paste_mark(B, W - 40, H - 36); B.save(out / "look-b.jpg", quality=93)

# C. nobody recognisable: plain figures on a dark plan of the gates, a ticket for each opening above
BACK = T.PETROL
g = np.array(img.convert("L")).astype(np.float32) / 255; g = cv2.GaussianBlur(g, (0, 0), 1.2)
base = np.array(T.PETROL, np.float32) * 0.75 + (g[..., None] * np.array([46, 74, 68], np.float32)); allm = np.zeros((H, W), bool)
for k in MASK: allm |= MASK[k]
a = np.clip(base, 0, 255).astype(np.uint8)
fl = cv2.inpaint(a, cv2.dilate(allm.astype(np.uint8), np.ones((15, 15), np.uint8)), 9, cv2.INPAINT_TELEA)
def soft(m): return cv2.GaussianBlur(m.astype(np.float32), (0, 0), 1.3)[..., None]
for k, c in (("bag", T.HAZE), ("c", T.TEXT), ("a", T.TEXT), ("d", T.TEXT), ("b", RED)):
    if k in MASK:
        e = soft(cv2.dilate(MASK[k].astype(np.uint8), np.ones((9, 9), np.uint8)) > 0); fl = fl * (1 - e) + np.array(T.INK) * e
        m = soft(MASK[k]); fl = fl * (1 - m) + np.array(c) * m
C = Image.fromarray(np.clip(fl, 0, 255).astype(np.uint8)); d = ImageDraw.Draw(C)
for who, x, n in LANES:
    bad = n > 1; ticket(d, x - 84, 146, 168, 72, T.ACCENT); text(d, (x - 26, 193), "Ticket", "Bold", 30, T.INK)
    for i in range(n): person(d, x + (i - (n - 1) / 2) * 84, 256, 104, RED if i else T.TEXT)
text(d, (716, 92), "1 ticket, 2 people", "ExtraBold", 72); synth(d); T.paste_bug(C); C.save(out / "look-c.jpg", quality=93)
