#!/usr/bin/env python3
"""A plain drawing of a boxed developer board, for the README diagram, and for images/board.jpg until there is a photo we may publish.

    uv run --with pillow --with numpy --with fonttools scripts/board_drawing.py images/src/assets/board-drawn.png

It is a symbol, not a likeness: the parts and ports are not the real board's.
"""
import math, os, sys
from PIL import Image, ImageDraw
sys.path.insert(0, os.path.expanduser("~/Projects/studio/brand"))
import tokens as T
Q = 3; W, H = 1200, 900; im = Image.new("RGBA", (W * Q, H * Q), (0, 0, 0, 0)); d = ImageDraw.Draw(im); c, s = math.cos(math.radians(30)), math.sin(math.radians(30))
P = lambda x, y, z: ((W / 2 + (x - y) * c) * Q, (H * .42 + (x + y) * s - z) * Q)          # x to the lower right, y to the lower left, z up; the lid's center at (0, 0)
A, B, D = 330, 300, 150                                                                  # half the length, half the depth, height


def face(pts, fill, line=T.HAZE, w=5): q = [P(*p) for p in pts]; d.polygon(q, fill=fill); d.line(q + q[:2], fill=line, width=w * Q, joint="curve")
def lid(x1, y1, x2, y2, fill, line=T.HAZE, w=4, z=0): face([(x1, y1, z), (x2, y1, z), (x2, y2, z), (x1, y2, z)], fill, line, w)
def block(x1, y1, x2, y2, h, fill, line=T.HAZE): face([(x1, y2, 0), (x2, y2, 0), (x2, y2, h), (x1, y2, h)], T.INK, line, 3); face([(x2, y1, 0), (x2, y2, 0), (x2, y2, h), (x2, y1, h)], T.INK, line, 3); lid(x1, y1, x2, y2, fill, line, 3, h)


face([(-A, B, 0), (A, B, 0), (A, B, -D), (-A, B, -D)], T.PETROL_LIT); face([(A, -B, 0), (A, B, 0), (A, B, -D), (A, -B, -D)], T.PETROL)
lid(-A, -B, A, B, T.LINE); lid(-A + 28, -B + 28, A - 28, B - 28, T.PETROL_LIT, w=3)
for x, w in ((-270, 100), (-140, 70), (-40, 70), (80, 170)): face([(x, B, -45), (x + w, B, -45), (x + w, B, -105), (x, B, -105)], T.INK, w=3)      # ports
for i in range(6): y = -220 + i * 78; face([(A, y, -40), (A, y + 34, -40), (A, y + 34, -112), (A, y, -112)], T.INK, w=2)                              # vents
block(-270, -250, 150, -205, 26, T.LINE); block(-270, -175, 150, -130, 26, T.LINE); block(205, -230, 270, 60, 26, T.LINE)                            # headers
block(-250, -40, -170, 200, 16, T.LINE); block(-80, -60, 130, 150, 24, T.PETROL, T.ACCENT); lid(-40, -20, 90, 110, T.PETROL_LIT, T.ACCENT, 4, 24)    # memory, the chip
im = im.resize((W, H), Image.LANCZOS); im.crop(im.getbbox()).save(sys.argv[1])
