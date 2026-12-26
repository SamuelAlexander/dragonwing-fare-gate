"""Drawing parts of the storyboard and the film. The colors and type come from the author's own brand folder, which is not in this repository."""
import os, sys
import cv2, numpy as np
from PIL import Image, ImageDraw, ImageFilter
sys.path.insert(0, os.path.expanduser("~/Projects/studio/brand"))
import fine as F, tokens as T, typo as Y  # noqa: E402,E401
W, H = 1920, 1080


def plate(im, x, y, parts, px, right=False, fill=T.INK, edge=None):
    d = ImageDraw.Draw(im); gap = px * .42; w = sum(Y.width(t, wt, px, tab=t[:1].isdigit()) for t, wt, _ in parts) + gap * (len(parts) - 1) + px; h = px * 1.55; x = x - w if right else x
    d.rectangle((x, y, x + w, y + h), fill=fill, outline=edge, width=2); q = x + px / 2
    for t, wt, c in parts: q += Y.put(d, (q, y + h / 2), t, wt, px, c, "lm", tab=t[:1].isdigit()) + gap
    return x, y, x + w, y + h


def ground(): return T.ground((W, H), "low", seed=7)


def caption(im, words): Y.put(ImageDraw.Draw(im), (W / 2, 68), words, "Bold", 54, T.TEXT, "mm")


def shadow(im, q, blur=20, dx=0, dy=14, a=150):
    sh = Image.new("L", im.size, 0); ImageDraw.Draw(sh).polygon([(x + dx, y + dy) for x, y in q], fill=a); im.paste(Image.new("RGB", im.size, (4, 8, 7)), (0, 0), sh.filter(ImageFilter.GaussianBlur(blur)))


def screen(im, pic, x, y, edge=T.LINE, w=2):
    shadow(im, [(x, y), (x + pic.width, y), (x + pic.width, y + pic.height), (x, y + pic.height)], 22); im.paste(pic, (x, y))
    ImageDraw.Draw(im).rectangle((x - w, y - w, x + pic.width + w - 1, y + pic.height + w - 1), outline=edge, width=w)


def plane(im, pic, x, cy, w, h, turn=.10, frame=T.HAZE):
    """A picture standing in the row, its right edge farther away. Returns a function from picture shares to the page."""
    ss = 2; pic = pic.convert("RGB").resize((w * ss, h * ss), Image.LANCZOS); ImageDraw.Draw(pic).rectangle((0, 0, w * ss - 1, h * ss - 1), outline=frame, width=3 * ss)
    q = np.float32([[x, cy - h / 2], [x + w, cy - h / 2 * (1 - turn)], [x + w, cy + h / 2 * (1 - turn)], [x, cy + h / 2]])
    m = cv2.getPerspectiveTransform(np.float32([[0, 0], [w * ss, 0], [w * ss, h * ss], [0, h * ss]]), q * ss)
    big = cv2.warpPerspective(np.dstack([np.asarray(pic), np.full((h * ss, w * ss), 255, np.uint8)]), m, (W * ss, H * ss), flags=cv2.INTER_AREA)
    lay = Image.fromarray(big).resize((W, H), Image.LANCZOS); shadow(im, q, 20, 16, 20, 170); im.paste(lay, (0, 0), lay)
    def to(u, v): r = m @ [u * w * ss, v * h * ss, 1]; return tuple(r[:2] / r[2] / ss)
    return to


def beam(im, a, b, col=T.TEXT):
    lay = Image.new("RGBA", im.size, (0, 0, 0, 0)); d = ImageDraw.Draw(lay); d.polygon([a[0], b[0], b[1], a[1]], fill=col + (30,))
    for p, q in zip(a, b): d.line([p, q], fill=col + (210,), width=3)
    im.paste(lay, (0, 0), lay)


def under(im, x, y, name, what, chip, mine=False):
    d = ImageDraw.Draw(im); w = Y.put(d, (x, y), name, "Bold", 34, T.ACCENT if mine else T.TEXT); plate(im, x + w + 14, y - 31, [(chip, "Bold", T.TEXT)], 20, fill=T.TEAL); Y.put(d, (x, y + 40), what, "SemiBold", 27, T.TEXT_2)


def arrow(im, x1, x2, y, col, words=None):
    d = ImageDraw.Draw(im); d.line((x1, y, x2 - 18, y), fill=col, width=6); d.polygon([(x2, y), (x2 - 24, y - 14), (x2 - 24, y + 14)], fill=col)
    if words: Y.put(d, ((x1 + x2) / 2, y - 24), words, "Bold", 26, T.TEXT, "ms")


def bezel(im, pic, x, y, b=12, foot=None):
    shadow(im, [(x - b, y), (x + pic.width + b, y), (x + pic.width + b, y + pic.height + b), (x - b, y + pic.height + b)], 24, 0, 16, 170); d = ImageDraw.Draw(im)
    if foot:
        c, yb = x + pic.width / 2, y + pic.height + b; d.polygon([(c - foot * .28, yb), (c + foot * .28, yb), (c + foot * .34, yb + foot * .4), (c - foot * .34, yb + foot * .4)], fill=(58, 65, 63))
        d.rounded_rectangle((c - foot, yb + foot * .4, c + foot, yb + foot * .4 + 12), 6, fill=(78, 87, 84))
    d.rounded_rectangle((x - b, y - b, x + pic.width + b, y + pic.height + b), 12, fill=(26, 30, 30), outline=(70, 78, 76), width=2); im.paste(pic, (x, y))


def ticket(d, x, y, w, h, fill=T.TEXT, ink=T.INK):
    """A paper ticket: two notches and a dashed tear line."""
    r = h * .13; d.rounded_rectangle((x, y, x + w, y + h), h * .12, fill=fill); c = x + w * .7
    for yy in (y, y + h): d.ellipse((c - r, yy - r, c + r, yy + r), fill=ink)
    for i in range(4): t = y + h * (.24 + .155 * i); d.line((c, t, c, t + h * .07), fill=ink, width=max(2, round(h * .03)))
    d.rectangle((x + w * .12, y + h * .28, x + w * .52, y + h * .38), fill=ink); d.rectangle((x + w * .12, y + h * .52, x + w * .4, y + h * .60), fill=ink)
