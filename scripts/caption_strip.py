#!/usr/bin/env python3
"""The caption strip under side-by-side clips: a name for each panel, that it is synthetic, and the mark. HEIGHT is the whole picture's, strip included.

    uv run --with pillow --with numpy --with fonttools --with opencv-python-headless scripts/caption_strip.py OUT.png WIDTH HEIGHT NAME [NAME ...]
"""
import os, sys
from PIL import Image, ImageDraw
sys.path.insert(0, os.path.expanduser("~/Projects/studio/brand"))
import tokens as T, typo as Y
from tiny import tiny
out, W, H, names = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), sys.argv[4:]; im = Image.new("RGB", (W, H), T.INK); d = ImageDraw.Draw(im); top = H - 124
for i, n in enumerate(names): Y.put(d, (W * (2 * i + 1) / (2 * len(names)), top + 48), n, "Bold", 36, T.TEXT, anchor="ms")
tiny(im, "Synthetic scenes", max(round(H * .015), 13), (W / 2, top + 100), "ms"); im = T.paste_bug(im) or im
im.convert("RGB").crop((0, top, W, H)).save(out)
