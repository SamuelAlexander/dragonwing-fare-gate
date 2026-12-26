#!/usr/bin/env python3
"""The video, from the rendered scene `film` and the app's own run on it: the demo only, no cards, and it ends on the second catch. Every shape from the same code.

    uv run --with pillow --with numpy --with fonttools --with opencv-python-headless scripts/film.py SCENE_DIR WORK APP_DIR OUT.mp4 --shape 16x9 [--still SECONDS OUT.jpg ...]

SCENE_DIR: frames/ (unstamped, 24 a second), masks/ and projection.json. WORK: film.lanes.json and film.taps.jsonl. APP_DIR: heads.jsonl of the app's run at 12 a second. Boxes and counts on the footage come from that run, through the same app code. The figures in the third shot are an illustration from the renderer's masks.
"""
import argparse, functools, json, multiprocessing as mp, os, pathlib, subprocess, sys
import cv2, numpy as np
from PIL import Image, ImageDraw, ImageFilter
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1])); sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent)); sys.path.insert(0, os.path.expanduser("~/Projects/studio/brand"))
import fine as F, tokens as T, typo as Y
from app.replay import read
from draw import states
ROOT = pathlib.Path(__file__).resolve().parents[1]; FPS = 24
SHAPES = {  # canvas; close shot: footage box (x, y, w, h) and panel box for the counters; all gates: footage box, its window (center x, y, width in detection pixels), the row of lane counts under it, caption box; ground; close, close2: its own windows for the close shots; safe: left and right limit of anything to read, where an app draws over the picture
    "16x9": dict(size=(1920, 1080), foot=(0, 0, 1180, 1080), side=(1250, 90, 1850, 960), foot2=(0, 136, 1920, 800), wide=(320, 298, 640), row=(946, 1066), cap=(60, 26, 1860, 130), ground="lap"),
    "4x3": dict(size=(1440, 1080), foot=(0, 0, 930, 1080), side=(975, 80, 1400, 960), foot2=(0, 136, 1440, 800), wide=(320, 305, 640), close2=(424, 238, 165), row=(946, 1066), cap=(50, 34, 1390, 130), ground="lap"),
    "4x5": dict(size=(1080, 1350), foot=(0, 0, 1080, 930), side=(60, 965, 1020, 1290), foot2=(0, 0, 1080, 860), wide=(320, 315, 540), row=(874, 1004), cap=(60, 1050, 1020, 1290), ground="tall"),
    "9x16": dict(size=(1080, 1920), foot=(0, 0, 1080, 1920), side=(60, 1165, 940, 1470), foot2=(0, 0, 1080, 1920), close=(320, 389, 215), close2=(414, 301, 215), wide=(325, 427, 600), row=(1094, 1224), safe=(60, 940), cap=(60, 1265, 940, 1470), ground="tall")}
ease = lambda x: (lambda u: u * u * (3 - 2 * u))(min(max(x, 0.0), 1.0))
CLOSE, CLOSE2 = (320, 330, 215), (439, 238, 190)          # crop center and width in detection pixels: the middle gate, and the right one for the last shot; all three gates: `wide` of the shape
FADE = ((0, 1), (930, 1), (1030, .7), (1150, 0), (1920, 0))      # 9:16: the picture fills the phone and fades into the ground above the two big counters: (y, how much of it is left)
FADE2 = ((0, 1), (1000, 1), (1094, .7), (1236, 0), (1920, 0))      # the same once all gates show: nothing of the picture is left where the caption starts

# A clean master, as every site compresses it again. Through 10 bits with one level of color noise, or the dark ground shows bands of color; HD color, and tagged so.
MASTER = ["-vf", "scale=out_color_matrix=bt709:out_range=tv:flags=accurate_rnd+full_chroma_int,format=yuv420p10le,noise=c1s=1:c2s=1,format=yuv420p", "-c:v", "libx264", "-preset", "slow", "-crf", "12", "-x264-params", "aq-mode=3", "-pix_fmt", "yuv420p",
          "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-color_range", "tv", "-movflags", "+faststart"]

# (name, seconds on screen, scene time at its start, scene time at its end). 22.4 s in all, one take of the scene at about half speed; the last shot moves in on the second catch and holds
SHOTS = [("catch", 6.5, 2.3, 5.0), ("wide", 7.5, 5.0, 9.4), ("figures", 5.4, 9.4, 12.3), ("again", 3.0, 12.3, 12.95)]
MOVE = 1.2          # seconds of `again` until the picture stands still
SAID = {"wide": ("A camera counts heads.", "Bags aren't counted.", 3.9), "figures": ("No face recognition.", "More people than tickets?\nIt alerts the staff.", 2.5), "again": ("", "More people than tickets?\nIt alerts the staff.", 0)}      # two lines, and when the second one comes


class Film:
    def __init__(self, scene, work, app, shape):
        self.scene, self.work = pathlib.Path(scene), pathlib.Path(work); self.__dict__.update(SHAPES[shape]); self.shape = shape; self.safe = SHAPES[shape].get("safe"); self.close = SHAPES[shape].get("close", CLOSE); self.close2 = SHAPES[shape].get("close2", CLOSE2); self.bleed = self.foot[3] == self.size[1] and self.foot[2] == self.size[0]; self.W, self.H = self.size
        self.cfg = json.load(open(self.work / "film.lanes.json")); taps = [json.loads(l) for l in open(self.work / "film.taps.jsonl")]
        self.S, self.events = states(self.cfg["lanes"], [], list(read(pathlib.Path(app) / "heads.jsonl")), taps, 12)
        prj = json.loads((self.scene / "projection.json").read_text()); self.col = {k: np.array([c * 255 if c in (0, 1) else 188 for c in v["mask_rgb"]]) for k, v in {**prj["people"], **prj.get("objects", {})}.items()}
        self.paper = T.ground(self.size, self.ground, seed=11).convert("RGB"); self.tall = self.shape in ("4x5", "9x16")
        self.fade = [np.interp(np.arange(self.H), *zip(*f)) for f in (FADE, FADE2)]
        self.at = np.cumsum([0] + [s[1] for s in SHOTS]); self.length = float(self.at[-1])

    @functools.lru_cache(maxsize=4)
    def raw(self, f, kind="frames"):
        """Picture f on a canvas twice as high as it is wide. The app sees the middle square, 640 detection pixels; a tall render has more above and below it."""
        im = Image.open(sorted((self.scene / kind).iterdir())[f]).convert("RGB"); w, h = im.size; c = Image.new("RGB", (w, 2 * w), T.INK if kind == "frames" else 0); c.paste(im, (0, (2 * w - h) // 2)); return c

    def words(self, d, box, text, size, weight="Bold", fill=T.TEXT, y=None, center=False):
        """Lines of `text` in the box, as large as asked or smaller until they fit; returns the y under them."""
        x1, y1, x2, _ = box; lines = text.split("\n"); size = min([size] + [int(size * (x2 - x1) / Y.width(l, weight, size)) for l in lines if Y.width(l, weight, size) > x2 - x1]); y = y1 if y is None else y
        for l in lines: Y.put(d, ((x1 + x2) / 2 if center else x1, y + size * 0.8), l, weight, size, fill, anchor="ms" if center else "ls"); y += size * 1.24
        return y

    def footage(self, tau, win, foot, fig=0.0):
        """The camera picture around `win`, in the box `foot`, with the app's boxes and line; fig: how far the figures have faded in."""
        f = min(int(tau * FPS + 1e-6), len(list((self.scene / "frames").iterdir())) - 1); s = self.S[min(int(tau * 12 + 1e-6), len(self.S) - 1)]; x, y, w, h = foot
        cw = win[2]; ch = cw * h / w; ox, oy = win[0] - cw / 2, win[1] - ch / 2; oy = oy if self.bleed else max(oy, 0); im = self.raw(f); k = im.width / 640; z = w / cw
        box = tuple(min(max(v * k, 0), e) for v, e in zip((ox, oy + 320, ox + cw, oy + 320 + ch), im.size * 2)); im = im.resize((w, h), Image.LANCZOS, box=box); at = lambda p: ((p[0] - ox) * z, (p[1] - oy) * z)
        if fig < 1:
            o = F.Overlay(im, s=max(w, min(h, 1080)) / 1200)
            for l in self.cfg["lanes"]: a, b = l["line"]; o.count_line(at(a), at(b), F.ALERT if s["lanes"].get(l["name"], (0, 0, False))[2] else F.ZONE)
            for p, x1, y1, x2, y2 in s["heads"]:
                if p >= 0.35: o.box((*at((x1, y1)), (x2 - x1) * z, (y2 - y1) * z))
            shot = o.render()
        if fig > 0:
            m = np.array(self.raw(f, "masks").resize((w, h), Image.NEAREST, box=box)).astype(int); plain = self.figures(im, m, s, at)
            shot = plain if fig >= 1 else Image.blend(shot, plain, fig)
        return shot, s

    def counts(self, im, s, on):
        """The row of lane counts, each under its gate and off the picture, so no head is ever covered; on: how far it has faded in."""
        over = im.copy(); d = ImageDraw.Draw(over); y1, y2 = self.row; ph = y2 - y1; z = self.foot2[2] / self.wide[2]; pw = (self.safe[1] - self.safe[0] - 32) / 3 if self.safe else z * 174 * .92; left = self.wide[0] - self.wide[2] / 2
        for i, l in enumerate(self.cfg["lanes"]):
            n, m, bad, _ = s["lanes"].get(l["name"], (0, 0, False, None)); cx = self.safe[0] + pw / 2 + i * (pw + 16) if self.safe else ((l["line"][0][0] + l["line"][1][0]) / 2 - left) * z; q = T.TEXT if n or m else T.TEXT_2
            d.rectangle((cx - pw / 2, y1, cx + pw / 2, y2), fill=T.ALERT_FILL if bad else T.INK, outline=T.ALERT if bad else None, width=3)
            Y.put(d, (cx, y1 + ph * .41), f"{n} ticket{'' if n == 1 else 's'}", "SemiBold", ph * .33, q, anchor="ms"); Y.put(d, (cx, y1 + ph * .86), f"{m} {'person' if m == 1 else 'people'}", "ExtraBold" if bad else "SemiBold", ph * (.43 if bad else .36), q, anchor="ms")
        return Image.blend(im, over, on)

    def figures(self, im, m, s, at):
        g = cv2.GaussianBlur(np.asarray(im.convert("L")).astype(np.float32) / 255, (0, 0), 1.2); base = np.array(T.PETROL, np.float32) * .75 + g[..., None] * np.array([60, 92, 85], np.float32)
        M = {k: (np.abs(m - c).max(2) < 12).astype(np.uint8) for k, c in self.col.items()}; M = {k: v for k, v in M.items() if v.sum() > 60}; r = (at((1, 0))[0] - at((0, 0))[0]) * 640 / 2160
        if r > 1.2: M = {k: (cv2.GaussianBlur(v.astype(np.float32), (0, 0), 1.4 * r) > .5).astype(np.uint8) for k, v in M.items()}      # enlarged: round off the mask's stairs; a sliver at the edge can vanish
        M = {k: v for k, v in M.items() if v.any()}; al = np.clip(sum(M.values()), 0, 1).astype(np.uint8) if M else None
        if M: q = 4; sm = cv2.inpaint(cv2.resize(base.astype(np.uint8), None, fx=1 / q, fy=1 / q), cv2.dilate(cv2.resize(al, None, fx=1 / q, fy=1 / q, interpolation=cv2.INTER_NEAREST), np.ones((7, 7), np.uint8)), 5, cv2.INPAINT_TELEA); big = cv2.resize(sm, im.size).astype(np.float32); e = cv2.GaussianBlur(cv2.dilate(al, np.ones((17, 17), np.uint8)).astype(np.float32), (0, 0), 4)[..., None]; base = base * (1 - e) + big * e
        soft = lambda v: cv2.GaussianBlur(v.astype(np.float32), (0, 0), 1.3)[..., None]; red = set(); near = 30 * (at((1, 0))[0] - at((0, 0))[0])
        for l in self.cfg["lanes"]:      # both people of the pair in a lane with an alert, as the app can't know who paid: b2 by the picture, and a2 with it
            if s["lanes"].get(l["name"], (0, 0, False))[2]: c = (at(l["line"][0])[0], at(l["line"][1])[0]); red |= {q for k, v in M.items() for q in (k, "a" + k[1:]) if k[0] == "b" and k[1].isdigit() and c[0] - near < np.median(np.where(v)[1]) < c[1] + near}
        for k in sorted(M, key=lambda k: np.where(M[k])[0].max()):
            e = soft(cv2.dilate(M[k], np.ones((9, 9), np.uint8))); base = base * (1 - e) + np.array(T.INK) * e; v = soft(M[k]); base = base * (1 - v) + np.array(T.HAZE if k.startswith(("bag", "pack")) else T.ALERT if k in red else T.TEXT) * v
        return Image.fromarray(np.clip(base, 0, 255).astype(np.uint8))

    def tag(self, im, foot, text="Synthetic scene", lift=0):
        """The tiny label every rendered picture carries, bottom left of the footage (brand, "On footage"): 1.5 % of the short side, white at 60 % with a soft shadow, no box."""
        x, y, w, h = foot; z = max(round(min(self.size) * .015), 10); m = round(min(self.size) * .03); p = (max(x + m, self.safe[0] if self.safe else 0), y + h - m - lift)
        shade = Image.new("L", im.size, 0); Y.put(ImageDraw.Draw(shade), p, text, "Medium", z, 255); shade = shade.filter(ImageFilter.GaussianBlur(z * .16)).point(lambda v: min(int(v * .9), 140)); im.paste((0, 0, 0), (0, 0), shade)
        word = Image.new("L", im.size, 0); Y.put(ImageDraw.Draw(word), p, text, "Medium", z, 153); im.paste((255, 255, 255), (0, 0), word)

    def counters(self, d, box, n, m, bad):
        x1, y1, x2, y2 = box; big = T.ALERT if bad else T.TEXT
        if self.tall:
            c = (x2 - x1) / 4; hgt = y2 - y1
            for cx, word, v, col in ((x1 + c, "Ticket" if n == 1 else "Tickets", n, T.TEXT), (x1 + 3 * c, "Person" if m == 1 else "People", m, big)): Y.put(d, (cx, y1 + hgt * .20), word, "Bold", hgt * .17, col, anchor="ms"); Y.put(d, (cx, y1 + hgt * .92), str(v), "ExtraBold", hgt * .82, col, anchor="ms")
            d.line((x1 + 2 * c, y1 + 10, x1 + 2 * c, y2 - 20), fill=T.LINE, width=3); return
        cx, h2 = (x1 + x2) / 2, (y2 - y1) / 2
        for i, (word, v, col) in enumerate((("Ticket" if n == 1 else "Tickets", n, T.TEXT), ("Person" if m == 1 else "People", m, big))): y = y1 + i * h2; Y.put(d, (cx, y + h2 * .20), word, "Bold", h2 * .15, col, anchor="ms"); Y.put(d, (cx, y + h2 * .86), str(v), "ExtraBold", h2 * .76, col, anchor="ms")
        d.line((cx - 150, y1 + h2 * 1.0, cx + 150, y1 + h2 * 1.0), fill=T.LINE, width=3)

    def frame(self, t):
        i = min(int(np.searchsorted(self.at, t, "right")) - 1, len(SHOTS) - 1); name, dur, a, b = SHOTS[i]; u = t - self.at[i]; im = self.paper.copy(); d = ImageDraw.Draw(im); tau = a + (b - a) * (min(u / MOVE, 1) if name == "again" else u / dur); drawn = name in ("figures", "again"); lane = "lane3" if name == "again" else "lane2"
        zoom = ease((u - 0.2) / 1.6) if name == "wide" else 1 - ease(u / MOVE) if name == "again" else float(name == "figures"); go = lambda a, b: tuple(p + (q - p) * zoom for p, q in zip(a, b)); foot = tuple(round(v) for v in go(self.foot, self.foot2)); words = ease((u - 1.5) / .4) if name == "wide" else 1 - ease(u / .5) if name == "again" else zoom
        pic, s = self.footage(tau, go(self.close2 if name == "again" else self.close, self.wide), foot, fig=ease((u - .1) / .7) if name == "figures" else float(drawn))
        if self.bleed: left = self.fade[0] * (1 - zoom) + self.fade[1] * zoom; im = Image.composite(pic, im, Image.fromarray(np.repeat((left * 255).astype(np.uint8)[:, None], self.W, 1)))
        if zoom < 1:            # the two big counters fade as the picture widens over them
            n, m, bad, _ = s["lanes"].get(lane, (0, 0, False, None)); full = im.copy(); self.counters(ImageDraw.Draw(full), self.side, n, m, bad); im = Image.blend(im, full, 1 - ease(zoom * 2.5))
        if words > 0:
            first, then, when = SAID[name]; text = first if u < when else then; full = im.copy()
            self.words(ImageDraw.Draw(full), self.cap, text if self.tall else text.replace("\n", " "), 84 if self.tall else 78, "ExtraBold", center=not self.tall); im = self.counts(Image.blend(im, full, words), s, words)
        if self.bleed: foot = (0, 0, self.W, round(self.side[1] + (self.row[0] - self.side[1]) * zoom))
        else: im.paste(pic, foot[:2])
        self.tag(im, foot, "Illustration of a synthetic scene" if drawn else "Synthetic scene", lift=round(16 + 32 * (1 - zoom)) if self.shape == "16x9" else 0)      # up close it stays clear of the light strip on the gate
        T.paste_mark(im, self.W - 44, self.H - (44 if self.shape != "9x16" else 460), "r"); return im


def start(args):
    global FILM; FILM = Film(*args); cv2.setNumThreads(1)


def draw(f): return np.asarray(FILM.frame(f / FPS)).tobytes()


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); [ap.add_argument(x) for x in ("scene", "work", "app", "out")]; ap.add_argument("--shape", choices=SHAPES, default="16x9"); ap.add_argument("--jobs", type=int, default=3); ap.add_argument("--still", nargs=2, action="append", default=[]); a = ap.parse_args()
    film = Film(a.scene, a.work, a.app, a.shape); print(f"{film.length:.1f} s", [(e["event"], e["lane"], round(e["t"], 2), e.get("tickets"), e.get("people")) for e in film.events])
    if a.still:
        for t, p in a.still: film.frame(float(t)).save(p, quality=92)
        sys.exit(0)
    ff = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{film.W}x{film.H}", "-r", str(FPS), "-i", "-", *MASTER, a.out], stdin=subprocess.PIPE)
    with mp.get_context("spawn").Pool(a.jobs, start, ((a.scene, a.work, a.app, a.shape),)) as pool:
        for b in pool.imap(draw, range(round(film.length * FPS)), chunksize=12): ff.stdin.write(b)
    ff.stdin.close(); sys.exit(ff.wait())
