"""The tiny label on every rendered picture (brand, "On footage"): 1.5 % of the short side and never under 10 px, white at 60 % with a soft shadow, no box, a single label per picture."""
import os, sys
from PIL import Image, ImageDraw, ImageFilter
sys.path.insert(0, os.path.expanduser("~/Projects/studio/brand"))
import typo as Y


def tiny(im, text="Synthetic scene", size=None, at=None, anchor="ls"):
    """`im` (RGB) with the label at `at`, the bottom left corner if not given."""
    z = size or max(round(min(im.size) * .015), 10); m = round(min(im.size) * .03); p = at or (m, im.height - m)
    shade = Image.new("L", im.size, 0); Y.put(ImageDraw.Draw(shade), p, text, "Medium", z, 255, anchor=anchor); shade = shade.filter(ImageFilter.GaussianBlur(z * .16)).point(lambda v: min(int(v * .9), 140)); im.paste((0, 0, 0), (0, 0), shade)
    word = Image.new("L", im.size, 0); Y.put(ImageDraw.Draw(word), p, text, "Medium", z, 153, anchor=anchor); im.paste((255, 255, 255), (0, 0), word); return im
