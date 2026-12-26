"""Storyboard stills for the explainer video, 1920 x 1080:

    uv run --with ai-edge-litert --with numpy --with opencv-python-headless --with pillow --with fonttools scripts/explainer/board.py OUT_FOLDER [frame numbers]

Every box, score, path, count, time and message comes from the board's own live run of the painted clip (results/paint/take1: trace.json, mqtt.log, speed.log) and from the
raw head scores saved on the NPU (scripts/paint/scores.py). From the Mac only: the cut-out that keeps the lane's outline behind people. The ticket reader is simulated, the station's screens are drawings.
"""
import json, math, os, re, sys
from functools import lru_cache
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import cv2, numpy as np
from PIL import Image, ImageDraw
from look import F, H, T, W, Y, arrow, beam, bezel, caption, ground, plane, plate, screen, ticket, under
ROOT = Path(__file__).resolve().parents[2]; RUN = ROOT / "results/paint/take1"; WORK = Path(os.environ["CLIP_DIR"])                  # the clip's frames, the saved scores and the lanes
R = json.loads((RUN / "trace.json").read_text()); FR = R["frames"]; SC = np.load(WORK / "take1-app/scores.npy").astype(np.float32)
LOG = [l.strip().split(" ", 1) for l in open(RUN / "mqtt.log")]; ALERT = next(b for t, b in LOG if '"mismatch"' in b); COUNTS = json.loads([b for t, b in LOG if t.endswith("counts")][-1])
n, s = re.search(r"(\d+) frames in ([\d.]+) s", (RUN / "speed.log").read_text()).groups(); FPS = math.floor(int(n) / float(s))
SW, SH = 1280, 720; K, OFF = SH / 640, (SW - SH) / 2                         # the app's 640 x 640 picture -> the camera's 1280 x 720
CAMF = WORK / "frames"; LANE = {"lane1": -.6, "lane2": .6}; NAME = {"lane1": "Lane 1", "lane2": "Lane 2"}; KEEP = .35
up = lambda x, y: (x * K + OFF, y * K)


def to(q):                                                                    # meters -> the camera's picture (scripts/paint/gate_scene.py)
    lens = 16.2 / 36 * SW; a = math.atan2(1.6, 1.9); x, y, z = q[0], q[1] + 1.9, q[2] - 3.2; dep = y * math.cos(a) - z * math.sin(a); return SW / 2 + lens * x / dep, SH / 2 - lens * (z * math.cos(a) + y * math.sin(a)) / dep


@lru_cache(None)
def raw(f): return cv2.imread(str(CAMF / f"{2 * f + 1:04d}.png"))             # the app's frame f is every second frame of the clip


@lru_cache(None)
def people(f):
    global SEG
    from cutout import Seg
    SEG = globals().get("SEG") or Seg(threads=4); return SEG(raw(f))


pil = lambda bgr: Image.fromarray(cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB))
clock = lambda t: f"00:{int(t):02d}.{int(t * 100 + 1e-6) % 100:02d}"
frame = lambda t: round(t * R["fps"])
line = lambda lane: [up(*p) for p in next(l for l in json.loads((WORK / "take1-app/lanes.json").read_text())["lanes"] if l["name"] == lane)["line"]]


HOLD = 1.0                                                                    # seconds a finished pass stays on the card


def counts(f, lane):
    """The lane's tickets and people as the app has them at frame f, whether it raised the alert, and whether they match: the pass ended, or 0.4 s went by since the last head."""
    t = FR[f]["t"]
    for g in range(f, -1, -1):
        v = FR[g]["lanes"][lane]
        if v is None and any(e["lane"] == lane and e["event"] == "pass" for e in FR[g]["events"]): v = FR[g - 1]["lanes"][lane]; done = True
        elif v: done = g < f or t - max([c["t"] for c in R["crossings"] if c["lane"] == lane and c["t"] <= t + 1e-3], default=t) >= .4 and v["tickets"] == v["people"]
        if v: return (0, 0, False, False) if t - FR[g]["t"] > HOLD else (v["tickets"], v["people"], v["alert"], done)
    return 0, 0, False, False


def view(f, size, crop=(0, 0, SW, SH), lanes=("lane1", "lane2"), red=None, boxes=True, trails=False, s=None, gate=False, only=None, dim=0):
    """The camera's picture of the app's frame f with its findings."""
    x0, y0, x1, y1 = crop; z = size[0] / (x1 - x0); m = np.float64([[z, 0, -x0 * z], [0, z, -y0 * z]]); at = lambda x, y: ((x - x0) * z, (y - y0) * z)
    im = pil(cv2.warpAffine(raw(f), m, size, flags=cv2.INTER_CUBIC)); clean = im.copy(); o = F.Overlay(im, s=s)
    for l in lanes: c = LANE[l]; o.zone([at(*to((c + a, b, 1.0))) for a, b in ((-.44, -.74), (.44, -.74), (.44, .74), (-.44, .74))], F.ALERT if l == red else F.ZONE)
    if lanes: a = cv2.warpAffine(people(f), m, size, flags=cv2.INTER_LINEAR); im = o.render(); im.paste(clean, (0, 0), Image.fromarray(np.uint8(np.clip(a, 0, 1) * 255)))
    o = F.Overlay(im, s=s); g = FR[f]; tr = g["tracks"]["lane2"]                  # both lanes' counters follow every head; lane 2's list is shown
    if gate: [o.count_line(at(*line(l)[0]), at(*line(l)[1]), F.ALERT if l == red else F.ZONE) for l in gate]
    if trails:
        for q in tr:
            p = [at(*up(x, y)) for _, x, y in q["path"][-14:]]
            if q["seen"] and len(p) > 2 and (only is None or q["id"] in only): o.trail(p, F.AZURE)
    if boxes:
        for p, a, b, c, d in g["heads"]: u, v = at(*up(a, b)); w, h = (c - a) * K * z, (d - b) * K * z; u > 0 and v > 0 and u + w < size[0] and v < size[1] - 12 and o.box((u, v, w, min(h, size[1] - v - 3)), F.AZURE)
    return o.render()


CAM = (1640, 922); CX, CY = (W - CAM[0]) // 2, 128


def card(im, x, y, lane, f, big=1.0):
    """Two totals of a lane, on the calm wall above it."""
    t, p, bad, done = counts(f, lane)
    if not t + p: return                                                   # nobody there: no card, so nothing seems to count back to 0
    ok = done and not bad; w, h = round(286 * big), round(196 * big); d = ImageDraw.Draw(im); k = big
    d.rectangle((x, y, x + w, y + h), fill=T.ALERT_FILL if bad else T.INK, outline=T.ALERT if bad else T.OK if ok else T.LINE, width=4 if bad or ok else 2); Y.put(d, (x + 20 * k, y + 42 * k), NAME[lane] + ", this pass", "Bold", round(28 * k), T.TEXT if bad else T.TEXT_2)
    for i, (a, b) in enumerate((("Tickets", t), ("People", p))): yy = y + (104 + 62 * i) * k; Y.put(d, (x + 20 * k, yy), a, "SemiBold", round(36 * k), T.TEXT); Y.put(d, (x + w - 22 * k, yy), str(b), "ExtraBold", round(56 * k), T.OK if ok else T.TEXT, "rs", tab=True)


def full(words, t, message=False, red=None, **kw):
    f = frame(t); im = ground(); caption(im, words); pic = view(f, CAM, red=red, **kw); plate(pic, 22, 22, [("CAM 1", "Bold", T.TEXT), ("Gates", "SemiBold", T.TEXT_2)], 26); plate(pic, CAM[0] - 22, 22, [(clock(FR[f]["t"]), "Bold", T.TEXT)], 26, right=True)
    card(pic, 40, 150, "lane1", f); card(pic, CAM[0] - 326, 150, "lane2", f)
    if message: plate(pic, 22, 74, [("MQTT", "Bold", T.INFO), ("faregate/event", "Bold", T.TEXT), (message, "SemiBold", T.TEXT)], 25)
    screen(im, pic, CX, CY, T.ALERT if red else T.LINE, 4 if red else 2); return im


def heat(f):
    """The model's own head score in each of its cells, 80 x 80, the best of its three grids, over the picture it got."""
    v = SC[f]; a = np.zeros((80, 80), np.float32); i = 0
    for g in (80, 40, 20): a = np.maximum(a, np.kron(v[i:i + g * g].reshape(g, g), np.ones((80 // g, 80 // g), np.float32)) * (1 if g == 80 else 1)); i += g * g
    im = raw(f)[:, int(OFF):int(OFF) + SH]; b = cv2.cvtColor(cv2.cvtColor(im, cv2.COLOR_BGR2GRAY), cv2.COLOR_GRAY2BGR).astype(np.float32) * .30 + np.float32([21, 23, 13]) * .6
    h = cv2.resize(a, (SH, SH), interpolation=cv2.INTER_NEAREST)[..., None]; c = np.float32(F.AZURE[::-1]); hot = np.float32([255, 255, 255]); col = np.where(h < .5, c, c + (hot - c) * (h - .5) * 1.6)
    out = b * (1 - np.clip(h * 1.5, 0, 1)) + col * np.clip(h * 1.5, 0, 1); out[::9] *= .86; out[:, ::9] *= .86; return pil(np.uint8(np.clip(out, 0, 255)))


PAIR = 2.75                                                                   # the freeze: both heads just before the line


def f1(): return full("I built a counter for tickets and people", .5, boxes=False)
def f2(): return full("YOLOX-S finds heads and my app follows them", 2.5, trails=True)


def f3():
    f = frame(PAIR); im = ground(); caption(im, "The model sees 2 separate heads in lane 2"); cy, base = 410, 742; g = FR[f]
    pair = sorted((h for h in g["heads"] if h[2] > 220), key=lambda h: h[2])       # lane 2's two, the front head first
    sq = view(f, (1000, 1000), (OFF, 0, OFF + SH, SH), lanes=(), boxes=False, s=1.5); a = plane(im, sq, 60, cy, 480, 480)
    b = plane(im, heat(f), 640, cy, 480, 480); beam(im, [a(1, .02), a(1, .98)], [b(0, 0), b(0, 1)])
    d = ImageDraw.Draw(im)
    for i, h in enumerate(pair):                                                # each head cut out of the camera's picture
        p, x1, y1, x2, y2 = h; cx, my = (x1 + x2) / 2, (y1 + y2) / 2; half = (y2 - y1) * .85; u, v = up(cx, my); r = half * K; z = 440 / (2 * r)
        c = pil(cv2.warpAffine(raw(f), np.float64([[z, 0, 220 - u * z], [0, z, 220 - v * z]]), (440, 440), flags=cv2.INTER_CUBIC)); w, hh = (x2 - x1) * K * z, (y2 - y1) * K * z
        ImageDraw.Draw(c).rectangle((220 - w / 2, 220 - hh / 2, 220 + w / 2, 220 + hh / 2), outline=F.AZURE, width=8); yy = cy - 124 + 248 * i; q = plane(im, c, 1240, yy, 226, 226, turn=.06)
        at = lambda x, y: b(x / 640, y / 640); beam(im, [at(cx + half, my - half), at(cx + half, my + half)], [q(0, 0), q(0, 1)]); ImageDraw.Draw(im).polygon([at(cx - half, my - half), at(cx + half, my - half), at(cx + half, my + half), at(cx - half, my + half)], outline=T.TEXT, width=3)
    d = ImageDraw.Draw(im); ln = 1530
    for i, h in enumerate(pair):
        yy = cy - 124 + 248 * i; Y.put(d, (ln, yy - 8), f"{h[0]:.2f}", "ExtraBold", 84, T.TEXT); Y.put(d, (ln + 196, yy - 8), "head", "SemiBold", 34, T.TEXT_2)
        d.rectangle((ln, yy + 22, 1860, yy + 44), fill=T.PETROL_LIT, outline=T.LINE, width=2); d.rectangle((ln, yy + 22, ln + 330 * h[0], yy + 44), fill=F.AZURE); q = ln + 330 * KEEP; d.rectangle((q - 2, yy + 12, q + 2, yy + 54), fill=T.TEXT); Y.put(d, (q, yy + 84), f"{KEEP} needed", "Bold", 24, T.TEXT, "ms")
    under(im, 60, base, "The picture", "640 x 640 pixels", "GPU"); under(im, 640, base, "YOLOX-S", "a head score for every cell", "NPU"); under(im, 1240, base, "2 heads", "each above the 0.35 limit", "CPU")
    Y.put(d, (60, 940), "2 heads", "ExtraBold", 104, F.AZURE); Y.put(d, (505, 940), "walking close together", "SemiBold", 40, T.TEXT_2); return im


def f4():
    """gates.py: a lane's tickets against the heads over its line, as two totals."""
    im = ground(); caption(im, "My Python code compares heads and tickets"); d = ImageDraw.Draw(im); C = [c for c in R["crossings"] if c["lane"] == "lane2"]; tap = next(r for r in R["taps"] if r["lane"] == "lane2"); e = json.loads(ALERT)
    f = frame(C[1]["t"]); x0, y0 = 650, 150; pic = view(f, (620, 700), (x0, y0, x0 + 372, y0 + 420), lanes=("lane2",), trails=True, gate=("lane2",), s=1.0); screen(im, pic, 60, 160)
    Y.put(d, (60, 916), "counter.py", "Bold", 34, T.ACCENT); plate(im, 60 + Y.width("counter.py", "Bold", 34) + 14, 885, [("CPU", "Bold", T.TEXT)], 20, fill=T.TEAL); Y.put(d, (60, 956), "counts each head as it crosses the line", "SemiBold", 27, T.TEXT_2)
    l, r, t0, t1 = 930, 1830, 2.0, 4.0; X = lambda t: l + (r - l) * (t - t0) / (t1 - t0); lx = 760
    for y, w in ((260, "Ticket"), (440, "Heads")): Y.put(d, (lx, y + 12), w, "Bold", 34, T.TEXT); d.line((l, y, r, y), fill=T.LINE, width=3)
    x = X(tap["seen"]); ticket(d, x - 52, 225, 104, 70); Y.put(d, (x, 338), f"{tap['seen']:.2f} s", "SemiBold", 27, T.TEXT_2, "ms"); Y.put(d, (x + 72, 246), "simulated reader", "SemiBold", 24, T.TEXT_2)
    for c in C:
        x = X(c["t"]); y = 440; d.rectangle((x - 58, y - 58, x + 58, y + 58), fill=T.PETROL_LIT, outline=F.AZURE, width=4); d.ellipse((x - 23, y - 40, x + 23, y + 12), fill=F.AZURE)       # the same sign for every head: the app knows totals, not who paid
        d.pieslice((x - 44, y + 18, x + 44, y + 92), 180, 360, fill=F.AZURE); Y.put(d, (x, 540), f"{c['t']:.2f} s", "SemiBold", 27, T.TEXT_2, "ms")
    x = X(e["t"]); d.line((x, 205, x, 560), fill=T.ALERT, width=5); Y.put(d, (x, 190), f"Alert {e['t']:.2f} s", "Bold", 30, T.ALERT, "ms")
    a, b = 760, 640; wd = 520; hh = 232
    for i, (num, word, col) in enumerate(((e["tickets"], "ticket", T.TEXT), (e["people"], "people", F.AZURE))): xx = a + i * (wd + 60); d.rectangle((xx, b, xx + wd, b + hh), fill=T.PETROL_LIT, outline=T.LINE, width=2); nw = Y.put(d, (xx + 36, b + 178), str(num), "ExtraBold", 190, col); Y.put(d, (xx + 36 + nw + 30, b + 178), word, "Bold", 70, T.TEXT)
    c = (a + wd + 30, b + hh / 2); d.ellipse((c[0] - 46, c[1] - 46, c[0] + 46, c[1] + 46), fill=T.ALERT_FILL, outline=T.ALERT, width=3); [d.rectangle((c[0] - 22, c[1] + s_ - 4, c[0] + 22, c[1] + s_ + 4), fill=T.TEXT) for s_ in (-10, 10)]; d.line((c[0] - 14, c[1] + 26, c[0] + 14, c[1] - 26), fill=T.TEXT, width=7)
    w = Y.put(d, (a, 940), "gates.py", "Bold", 34, T.ACCENT); plate(im, a + w + 14, 909, [("CPU", "Bold", T.TEXT)], 20, fill=T.TEAL); Y.put(d, (a, 980), "waits 0.4 s for a late ticket, then sends the alert", "SemiBold", 27, T.TEXT_2); return im


def short(m):
    """The message as it was sent, less the fields a viewer doesn't need: dots show where."""
    e = json.loads(m); return "{" + ", ".join(f"{json.dumps(k)}: {json.dumps(e[k])}" for k in ("event", "lane", "t")) + ', ... ' + ", ".join(f"{json.dumps(k)}: {json.dumps(e[k])}" for k in ("text",)) + "}"


def f5(): return full("The alert is for the lane, not for a person", json.loads(ALERT)["t"], message=short(ALERT), red="lane2")
def f6(): return full("Also close, but with 2 tickets: no alert", 6.0)


def desk(w, h):
    """The station's screen, a drawing: only what the message says."""
    e = json.loads(ALERT); k = w / 1000; im = Image.new("RGB", (w, h), T.PETROL); d = ImageDraw.Draw(im); d.rectangle((0, 0, w, 96 * k), fill=T.INK); Y.put(d, (34 * k, 48 * k), "Station desk", "Bold", round(40 * k), T.TEXT, "lm")
    d.rectangle((34 * k, 128 * k, w - 34 * k, h - 34 * k), fill=T.ALERT_FILL, outline=T.ALERT, width=max(2, round(4 * k))); x = 74 * k
    Y.put(d, (x, 212 * k), "Lane 2", "SemiBold", round(46 * k), T.TEXT); Y.put(d, (x, 318 * k), "1 ticket,", "ExtraBold", round(92 * k), T.TEXT); Y.put(d, (x, 418 * k), "2 people", "ExtraBold", round(92 * k), T.TEXT); Y.put(d, (x, 502 * k), f"{e['t']} s into the clip", "SemiBold", round(42 * k), T.TEXT); return im


def table(w, h):
    """The counts per lane, a drawing with the numbers of the board's last message."""
    k = w / 640; im = Image.new("RGB", (w, h), T.PETROL); d = ImageDraw.Draw(im); d.rectangle((0, 0, w, 96 * k), fill=T.INK); Y.put(d, (34 * k, 48 * k), "This clip", "Bold", round(40 * k), T.TEXT, "lm")
    for x, t in ((400, "Tickets"), (606, "People")): Y.put(d, (x * k, 162 * k), t, "SemiBold", round(32 * k), T.TEXT_2, "rs")
    for i, r in enumerate(COUNTS):
        y = (262 + 118 * i) * k; bad = r["extra"] > 0; d.line((34 * k, y - 78 * k, w - 34 * k, y - 78 * k), fill=T.LINE, width=2); Y.put(d, (34 * k, y), NAME[r["lane"]], "Bold", round(44 * k), T.TEXT)
        for x, v in ((400, r["tickets"]), (606, r["people"])): Y.put(d, (x * k, y), str(v), "ExtraBold", round(64 * k), T.WARN if bad and x == 606 else T.TEXT, "rs")
    return im


STEPS = [("Decode", "the video", "Codec"), ("Resize", "to 640 x 640", "GPU"), ("YOLOX-S", "finds heads", "NPU"), ("counter.py", "over the line?", "CPU"), ("gates.py", "enough tickets?", "CPU"), ("MQTT", "sends alert", "CPU")]


def f7():
    im = ground(); caption(im, "Video stays on the board. Only numbers leave."); d = ImageDraw.Draw(im); head = lambda x, t, s: (Y.put(d, (x, 176 if s else 214), t, "Bold", 36), s and Y.put(d, (x, 214), s, "SemiBold", 25, T.TEXT_2)); f = frame(json.loads(ALERT)["t"] + .25)
    head(60, "Camera", ""); pic = view(f, (380, 400), (600, 130, 980, 530), lanes=("lane2",), red="lane2", s=.62); screen(im, pic, 60, 244)
    Y.put(d, (60, 730), "Ticket reader", "Bold", 36); Y.put(d, (60, 768), "simulated", "SemiBold", 25, T.TEXT_2); d.rectangle((60, 794, 440, 1000), fill=T.PETROL_LIT, outline=T.LINE, width=2); ticket(d, 170, 826, 160, 106); Y.put(d, (250, 976), "Ticket in lane 2", "Bold", 27, T.TEXT, "ms")
    x0, x1 = 560, 1360; head(x0, "Dragonwing IQ-9075", "everything here runs on the board"); screen(im, Image.open(ROOT / "images/board.jpg").convert("RGB").crop((0, 290, 1500, 1171)).resize((x1 - x0, 470), Image.LANCZOS), x0, 244)
    plate(im, x0 + 18, 262, [(str(FPS), "ExtraBold", T.ACCENT), ("frames a second, from a file", "SemiBold", T.TEXT)], 36); cw, ch, g = 258, 132, 13
    for i, (n_, s_, c) in enumerate(STEPS):
        x, y = x0 + (i % 3) * (cw + g), 742 + (i // 3) * (ch + 12); mine = n_.endswith(".py"); d.rectangle((x, y, x + cw, y + ch), fill=T.PETROL_LIT, outline=T.ACCENT if mine else T.LINE, width=2); Y.put(d, (x + 14, y + 40), n_, "Bold", 29, T.ACCENT if mine else T.TEXT); Y.put(d, (x + 14, y + 72), s_, "SemiBold", 22, T.TEXT_2); q = plate(im, x + 14, y + 88, [(c, "Bold", T.TEXT)], 19, fill=T.TEAL)[2]; Y.put(d, (x + cw - 14, y + 40), str(i + 1), "Bold", 27, T.TEXT_2, "rs"); mine and Y.put(d, (q + 12, y + 110), "my code", "SemiBold", 22, T.ACCENT)
    arrow(im, 456, x0 - 14, 450, T.INFO, "Video"); arrow(im, 456, x0 - 14, 890, T.INFO, "MQTT"); xs = 1520; head(xs, "Station", ""); bezel(im, desk(340, 196), xs, 258, 10, foot=44); Y.put(d, (xs + 170, 552), "Station desk", "SemiBold", 26, T.TEXT_2, "ms")
    bezel(im, table(340, 232), xs, 640, 10, foot=44); Y.put(d, (xs + 170, 970), "Counts per lane", "SemiBold", 26, T.TEXT_2, "ms"); arrow(im, x1 + 16, xs - 24, 360, T.ALERT, "Alert"); arrow(im, x1 + 16, xs - 24, 765, T.INFO, "Counts"); return im


def f8():
    im = ground(); caption(im, "Staff get the lane and the counts, no picture"); bezel(im, desk(1000, 580), 100, 200, 20, foot=120); bezel(im, table(640, 450), 1210, 265, 18, foot=90); d = ImageDraw.Draw(im); Y.put(d, (1530, 905), "Counts per lane", "SemiBold", 32, T.TEXT_2, "ms"); Y.put(d, (600, 905), "Alert, over MQTT", "SemiBold", 32, T.TEXT_2, "ms"); return im


if __name__ == "__main__":
    out = Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
    for n in sys.argv[2:] or "12345678": im = globals()["f" + n](); T.paste_bug(im); im.save(out / f"frame-{n}.png"); print(n, end=" ", flush=True)
