#!/usr/bin/env python3
"""The README's picture of the board, images/board.jpg: Sam's own photo once it is there, our drawing until then.

    uv run --with pillow --with numpy --with fonttools scripts/board_picture.py

Save the photo as images/src/assets/board-photo.jpg and run this again; nothing else changes. It is turned upright, made at most 1600 x 1200 and saved
without the camera's data (a phone writes the place into it).
"""
import os, pathlib, sys
from PIL import Image, ImageOps
sys.path.insert(0, os.path.expanduser("~/Projects/studio/brand"))
import tokens as T
A = pathlib.Path(__file__).resolve().parents[1] / "images"; photo = A / "src/assets/board-photo.jpg"
if photo.exists(): im = ImageOps.exif_transpose(Image.open(photo)).convert("RGB"); im.thumbnail((1600, 1200), Image.LANCZOS)
else:
    im = Image.open(A / "src/assets/ground-low-1600x1200.png").convert("RGB"); b = ImageOps.contain(Image.open(A / "src/assets/board-drawn.png"), (1100, 900), Image.LANCZOS); im.paste(b, ((im.width - b.width) // 2, (im.height - b.height) // 2), b)
im = Image.frombytes("RGB", im.size, im.tobytes()); (T.paste_bug(im) or im).convert("RGB").save(A / "board.jpg", quality=90); print("images/board.jpg", im.size, "from the photo" if photo.exists() else "from the drawing: no photo yet")
