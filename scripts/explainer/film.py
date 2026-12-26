"""The explainer film: film.py masks | clock | still <wide|tall> <out folder> <second> ... | render <wide|tall|hero> <out.mp4> [--part i/n]

Everything the app says comes from board.py's sources, the board's own run. Added for the eye only: the clip runs slower than real time, so pictures and boxes between two
frames are worked out from both (optical flow), boxes are averaged over three app frames, and a head missed for a single app frame keeps its box.
Scores, counts, alerts and the clock are always the app's own at that frame, never averaged. A head gets its box once the app has seen it 4 times, which is
also when the app may count it. The green card is the film's own sign: tickets and people match and 0.4 s went by since the last head; the app's "pass" message comes later.
"""
import json, os, subprocess, sys
from functools import lru_cache
from pathlib import Path
import cv2, numpy as np
from PIL import Image, ImageDraw
import board as B, fine as F, look, tokens as T, typo as Y

cv2.setNumThreads(2)
FPS, N, SW, SH = 30, 192, B.SW, B.SH
MASKS = B.WORK / "masks.npz"
HITS = 4                                                                      # app/counter.py, min_hits
FREEZE, HIT = 66, 90                                                          # clip frames: both heads before the line; the alert
ease = lambda x: (lambda c: c * c * (3 - 2 * c))(min(max(x, 0.0), 1.0))
span = lambda t, a, b: min(max((t - a) / (b - a), 0.0), 1.0)
rgb = lambda c: tuple(int(v) for v in c)
mixq = lambda a, b, u: np.float32(a) + (np.float32(b) - np.float32(a)) * u


# ---- the clip, also between its frames ----
ALL, ZM = [], {}


def load():
    ALL.extend(cv2.imread(str(B.CAMF / f"{k + 1:04d}.png")) for k in range(N)); ZM["m"] = np.load(MASKS)["m"]; assert len(ZM["m"]) == N


@lru_cache(12)
def clip(k): return cv2.cvtColor(ALL[k], cv2.COLOR_BGR2RGB)


@lru_cache(8)
def flow(k):
    g = [cv2.cvtColor(clip(i), cv2.COLOR_RGB2GRAY) for i in (k, k + 1)]; d = cv2.DISOpticalFlow_create(cv2.DISOPTICAL_FLOW_PRESET_MEDIUM); return d.calc(g[0], g[1], None), d.calc(g[1], g[0], None)


GX, GY = np.meshgrid(np.arange(SW, dtype=np.float32), np.arange(SH, dtype=np.float32))


def between(a, b, k, u):
    """Picture a (frame k) moved u of the way to b (frame k + 1)."""
    f, r = flow(k); p = cv2.remap(a, GX - u * f[..., 0], GY - u * f[..., 1], cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
    q = cv2.remap(b, GX - (1 - u) * r[..., 0], GY - (1 - u) * r[..., 1], cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE); return cv2.addWeighted(p, 1 - u, q, u, 0)


def picture(kf):
    k = int(min(kf, N - 1)); u = kf - k
    if u < .04 or k + 1 >= N: return clip(k), ZM["m"][k]
    return between(clip(k), clip(k + 1), k, u), between(ZM["m"][k], ZM["m"][k + 1], k, u)


# ---- what the app knew ----
app = lambda kf: int(min(kf + 1e-6, N - 1)) // 2                               # the app reads every second frame of the clip


@lru_cache(None)
def tracks(f):
    """Track -> its head box in the camera's picture and its sightings, for the app's frame f."""
    out = {}
    for q in B.FR[f]["tracks"]["lane2"]:
        if q["seen"]:
            _, x, y = q["path"][-1]; h = min(B.FR[f]["heads"], key=lambda h: abs((h[1] + h[3]) / 2 - x) + abs((h[2] + h[4]) / 2 - y)); out[q["id"]] = (np.float32([*B.up(*h[1:3]), *B.up(*h[3:5])]), q["hits"])
    return out


@lru_cache(None)
def smooth(f, i):
    near = {g: tracks(g)[i] for g in range(max(f - 1, 0), min(f + 2, len(B.FR))) if i in tracks(g)}
    if not (f in near or f - 1 in near and f + 1 in near) or max(v[1] for g, v in near.items() if g <= f) < HITS: return None
    return np.mean([v[0] for v in near.values()], 0)


def box(kf, i):
    f = min(kf / 2, len(B.FR) - 1); g = int(f); a, b = smooth(g, i), smooth(min(g + 1, len(B.FR) - 1), i); return a if a is None or b is None else a + (b - a) * (f - g)


def trail(kf, i):
    f = app(kf); q = next((q for q in B.FR[f]["tracks"]["lane2"] if q["id"] == i), None); b = box(kf, i)
    if q is None or b is None: return []
    p = np.float32([B.up(x, y) for _, x, y in q["path"][-13:-1]] or np.zeros((0, 2)))
    if len(p) > 2: p[1:-1] = (p[:-2] + p[1:-1] + p[2:]) / 3
    return [*p, ((b[0] + b[2]) / 2, (b[1] + b[3]) / 2)]


# ---- layouts ----
class Wide:
    name, W, H = "wide", 1920, 1080
    cap, cap_px, cap_w = 68, 54, 1800
    cam, win = (140, 128, 1640, 922), (0, 0, 1280, 720)
    cards, msg = ((40, 150), (1314, 150)), (1758, 494, 25)
    pic, grid = (60, 410, 480, 480), (640, 410, 480, 480)
    crops, score, bar = ((1240, 286, 226, 226), (1240, 534, 226, 226)), 1530, 330
    words3, total = ((60, 742), (640, 742), (1240, 742)), (60, 940)
    panel, pwin = (60, 160, 620, 700), (650, 150, 1022, 570)
    counter, gates, wrap = (60, 916), (760, 940), False
    time, rows, names4 = (930, 1830), (260, 440), 760
    boxes = ((760, 640, 520, 232), (1340, 640, 520, 232))
    heads7 = ((60, 214), (560, 176), (1520, 214), (60, 730))          # a head without a second line stands right above its picture
    camera2, cwin2 = (60, 244, 380, 400), (370, 0, 940, 600)
    reader, photo, photo_crop = (60, 794, 380, 206), (560, 244, 800, 470), (0, 290, 1500, 1171)
    steps, cols, card7 = (560, 742), 3, (258, 132, 13, 12)
    arrows = (((456, 450), (546, 450), "Video"), ((456, 890), (546, 890), "MQTT"), ((1376, 360), (1496, 360), "Alert"), ((1376, 765), (1496, 765), "Counts"))
    desk, table, foot = (1520, 258, 340, 197), (1520, 640, 340, 239), 44
    desk2, table2 = (100, 200, 1000, 580), (1210, 265, 640, 450)
    names, names2 = ((1690, 552), (1690, 970)), ((600, 905), (1530, 905))


class Tall:
    name, W, H = "tall", 1080, 1350
    cap, cap_px, cap_w = 80, 56, 1000
    cam, win = (30, 166, 1020, 863), (250, 0, 1030, 660)
    cards, msg = ((30, 1048), (550, 1048)), (30, 1204, 28)
    pic, grid = (40, 400, 460, 460), (580, 400, 460, 460)
    crops, score, bar = ((40, 860, 210, 210), (40, 1092, 210, 210)), 310, 690
    words3, total = ((40, 684), (580, 684), (40, 1254)), None
    panel, pwin = (40, 170, 480, 542), (650, 150, 1022, 570)
    counter, gates, wrap = (560, 300), (560, 520), True
    time, rows, names4 = (200, 1030), (805, 945), 40
    boxes = ((40, 1062, 475, 190), (565, 1062, 475, 190))
    heads7 = ((40, 240), (430, 206), (40, 1078), (40, 624))
    camera2, cwin2 = (40, 262, 270, 296), (370, 0, 940, 625)
    reader, photo, photo_crop = (40, 684, 270, 236), (430, 262, 610, 334), (0, 330, 1500, 1151)
    steps, cols, card7 = (430, 612), 2, (299, 102, 12, 10)
    arrows = (((322, 429), (418, 429), "Video"), ((322, 800), (418, 800), "MQTT"), ((500, 948), (500, 1036), "Alert"), ((850, 948), (850, 1036), "Counts"))
    desk, table, foot = (270, 1052, 384, 223), (702, 1052, 300, 211), None
    desk2, table2 = (60, 200, 960, 557), (240, 830, 600, 422)
    names, names2 = (None, None), (None, None)


class Hero:
    """The README's opening: the camera's picture alone, 4:3, at half speed."""
    name, W, H = "hero", 1440, 1080
    cam, win, cards = (0, 0, 1440, 1080), (160, 0, 1120, 720), ((36, 110), (1036, 110))
    end, slow = 152, 2.0


# ---- small things drawn once ----
@lru_cache(None)
def ground(L): return np.asarray(T.ground((L.W, L.H), "low", seed=7).convert("RGB")).copy()


@lru_cache(None)
def words(s, weight, px, col, pad=6):
    tab = s[:1].isdigit(); im = Image.new("RGBA", (round(Y.width(s, weight, px, tab=tab)) + 2 * pad, round(px * 1.45)), rgb(col) + (0,)); Y.put(ImageDraw.Draw(im), (pad, px * 1.05), s, weight, px, rgb(col) + (255,), "ls", tab=tab); return np.asarray(im), pad, px * 1.05


def paste(page, a, x, y, k=1.0):
    """An RGBA picture on the page, k: how much of it is there."""
    if k <= .003: return
    x, y = round(x), round(y); x0, y0, x1, y1 = max(x, 0), max(y, 0), min(x + a.shape[1], page.shape[1]), min(y + a.shape[0], page.shape[0])
    if x1 <= x0 or y1 <= y0: return
    p = a[y0 - y:y1 - y, x0 - x:x1 - x]; m = p[..., 3:].astype(np.float32) * (k / 255); q = page[y0:y1, x0:x1]; q[:] = np.uint8(q * (1 - m) + p[..., :3] * m + .5)


def text(page, x, y, s, weight, px, col, anchor="l", k=1.0):
    a, pad, up = words(s, weight, px, col); w = a.shape[1] - 2 * pad; paste(page, a, x - pad - {"l": 0, "m": w / 2, "r": w}[anchor], y - up, k); return w


solid = lambda im: np.dstack([np.asarray(im.convert("RGB")), np.full((im.height, im.width), 255, np.uint8)])


@lru_cache(None)
def plate(parts, px, fill=T.INK):
    w = sum(Y.width(t, wt, px, tab=t[:1].isdigit()) for t, wt, _ in parts) + px * .42 * (len(parts) - 1) + px; im = Image.new("RGB", (round(w), round(px * 1.55)), rgb(fill)); d, q = ImageDraw.Draw(im), px / 2
    for t, wt, c in parts: q += Y.put(d, (q, px * 1.55 / 2), t, wt, px, rgb(c), "lm", tab=t[:1].isdigit()) + px * .42
    return solid(im)


def caption(page, L, t):
    for a, b, s in CAPS:
        k = min(span(t, a, a + .18), 1 - span(t, b - .12, b))
        if k <= 0: continue
        ls = [s.replace("|", "")] if Y.width(s.replace("|", ""), "Bold", L.cap_px) <= L.cap_w else [w.strip() for w in s.replace(". ", ".|").split("|")] if "|" in s or ". " in s else Y.balance(s, "Bold", L.cap_px, L.cap_w, 2)
        for i, ln in enumerate(ls): text(page, L.W / 2, L.cap + L.cap_px * (.36 + 1.18 * (i - (len(ls) - 1) / 2)), ln, "Bold", L.cap_px, T.TEXT, "m", k)


def poly(page, pts, col, a=1.0):
    if a <= .003: return
    lay = page.copy(); cv2.fillPoly(lay, [np.int32(np.round(np.float32(pts) * 16))], rgb(col), cv2.LINE_AA, 4); cv2.addWeighted(lay, a, page, 1 - a, 0, page)


def lines(page, pts, col, w, a=1.0, closed=False):
    if a < .003: return
    if a < 1: lay = page.copy(); lines(lay, pts, col, w, 1.0, closed); cv2.addWeighted(lay, a, page, 1 - a, 0, page); return
    cv2.polylines(page, [np.int32(np.round(np.float32(pts) * 16))], closed, rgb(col), max(1, round(w)), cv2.LINE_AA, 4)


def shadow(page, q, k=1.0, blur=20, off=(12, 18)):
    x0, y0 = np.floor(np.min(q, 0)).astype(int) - 3 * blur; x1, y1 = np.ceil(np.max(q, 0)).astype(int) + 3 * blur + max(off); x0, y0, x1, y1 = max(x0, 0), max(y0, 0), min(x1, page.shape[1]), min(y1, page.shape[0])
    if x1 <= x0 or y1 <= y0 or k <= 0: return
    s = 4; m = np.zeros(((y1 - y0) // s + 1, (x1 - x0) // s + 1), np.float32); cv2.fillPoly(m, [np.int32((np.float32(q) + off - (x0, y0)) / s)], 1.0)
    m = cv2.resize(cv2.GaussianBlur(m, (0, 0), blur / s), (x1 - x0, y1 - y0))[..., None] * .62 * k; p = page[y0:y1, x0:x1]; p[:] = np.uint8(p * (1 - m) + np.float32((4, 8, 7)) * m)


def quad(r): x, y, w, h = r; return np.float32([[x, y], [x + w, y], [x + w, y + h], [x, y + h]])
def tilt(r, turn=.10): x, cy, w, h = r; return np.float32([[x, cy - h / 2], [x + w, cy - h / 2 * (1 - turn)], [x + w, cy + h / 2 * (1 - turn)], [x, cy + h / 2]])


def put(page, im, win, q, edge=None, w=2, k=1.0):
    """The part `win` (x0, y0, x1, y1) of a picture onto four corners of the page. Returns picture -> page."""
    x0, y0, x1, y1 = win; q = np.float32(q); m = cv2.getPerspectiveTransform(np.float32([[x0, y0], [x1, y0], [x1, y1], [x0, y1]]), q)
    a0, b0 = np.maximum(np.floor(np.min(q, 0)).astype(int) - 1, 0); a1, b1 = np.minimum(np.ceil(np.max(q, 0)).astype(int) + 2, (page.shape[1], page.shape[0]))
    if a1 > a0 and b1 > b0 and k > 0:
        s = np.float64([[1, 0, -a0], [0, 1, -b0], [0, 0, 1]]) @ m; z = np.linalg.norm(q[1] - q[0]) / (x1 - x0)
        if z < .5: im = cv2.resize(im, None, fx=.5, fy=.5, interpolation=cv2.INTER_AREA); s = s @ np.diag([2.0, 2.0, 1.0])          # warpPerspective has no area filter
        out = cv2.warpPerspective(im, s, (a1 - a0, b1 - b0), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE); c = np.zeros((b1 - b0, a1 - a0), np.uint8)
        cv2.fillPoly(c, [np.int32(np.round((q - (a0, b0)) * 16))], 255, cv2.LINE_AA, 4); c = np.float32(c)[..., None] * (k / 255); p = page[b0:b1, a0:a1]; p[:] = np.uint8(p * (1 - c) + out * c + .5)
        if edge: lines(page, q, edge, w, k, True)

    def to(x, y): r = m @ [x, y, 1]; return r[:2] / r[2]
    return to


# ---- the camera's picture with what the app draws on it, at twice its size ----
def solve(draw):
    """What fine.py draws, as a layer with its own transparency: drawn on black and on white, then taken apart. It never changes, so once is enough."""
    base = Image.fromarray(clip(0)).resize((SW * 2, SH * 2)); lum = F.Overlay(base).lum; out = []
    for g in (0, 255): o = F.Overlay(Image.new("RGB", base.size, (g,) * 3)); o.lum = lum; draw(o); out.append(np.asarray(o.render(), np.float32))
    return np.dstack([out[0], np.clip(1 - (out[1] - out[0]).mean(2) / 255, 0, 1)])                                # color already times its share


@lru_cache(None)
def layer(what, col):
    if what == "gate": a, b = (np.float32(p) * 2 for p in B.line("lane2")); return solve(lambda o: o.count_line(tuple(a), tuple(b), col))
    c = B.LANE[what]; return solve(lambda o: o.zone([tuple(2 * v for v in B.to((c + a, b, 1.0))) for a, b in ((-.44, -.74), (.44, -.74), (.44, .74), (-.44, .74))], col))


TOP = 2 * 330                                                                 # nothing is painted above this row


def scene(kf, shown=1.0, red=0.0, gate=0.0, lane1=1.0, lane2=1.0):
    """shown: how much of the lanes is drawn, from left to right; red: how much of lane 2 has turned; lane1, lane2: how much of each lane is there."""
    im, m = picture(kf); big = cv2.resize(im, (SW * 2, SH * 2), interpolation=cv2.INTER_CUBIC); p = big[TOP:]
    if shown > 0 and lane1 + lane2 > 0:
        free = 1 - np.float32(cv2.resize(m, (SW * 2, SH * 2), interpolation=cv2.INTER_LINEAR)[TOP:]) / 255
        if shown < 1: free = free * np.clip((shown * 1.1 - np.linspace(0, 1, SW * 2, dtype=np.float32)) / .06, 0, 1)[None]
        calm, loud = layer("lane2", F.ZONE)[TOP:], layer("lane2", F.ALERT)[TOP:]; z = calm if red <= 0 else loud if red >= 1 else calm * (1 - red) + loud * red; z = z * lane2 + layer("lane1", F.ZONE)[TOP:] * lane1
        p[:] = np.uint8(np.clip(p * (1 - z[..., 3:] * free[..., None]) + z[..., :3] * free[..., None], 0, 255))
    if gate > 0: z = layer("gate", F.ZONE)[TOP:] * gate; p[:] = np.uint8(np.clip(p * (1 - z[..., 3:]) + z[..., :3], 0, 255))
    return big


def state(kf, lane):
    """Tickets, people, alert and match of the lane's open pass, as the app had them at this frame. Zeros: nobody there."""
    f = app(kf); v = B.FR[f]["lanes"][lane]
    if v is None: return 0, 0, False, False
    last = max([c["t"] for c in B.R["crossings"] if c["lane"] == lane and c["t"] <= B.FR[f]["t"] + 1e-3], default=99); return v["tickets"], v["people"], v["alert"], v["tickets"] == v["people"] and B.FR[f]["t"] - last >= .4


@lru_cache(None)
def card(L, lane, t, p, bad, ok):
    if L is Hero: im = Image.fromarray(card(Wide, lane, t, p, bad, ok)[..., :3]).resize((368, 253), Image.LANCZOS); return solid(im)
    if L is Wide:
        im = Image.new("RGB", (287, 197)); d = ImageDraw.Draw(im); at = ((20, 42), (20, 104), (265, 104), (20, 166), (265, 166)); s = (28, 36, 56)
    else: im = Image.new("RGB", (500, 138)); d = ImageDraw.Draw(im); at = ((20, 42), (20, 112), (224, 112), (270, 112), (478, 112)); s = (30, 38, 66)
    d.rectangle((0, 0, im.width - 1, im.height - 1), fill=T.ALERT_FILL if bad else T.INK, outline=T.ALERT if bad else T.OK if ok else T.LINE, width=4 if bad or ok else 2); Y.put(d, at[0], B.NAME[lane] + ", this pass", "Bold", s[0], T.TEXT if bad else T.TEXT_2)
    for i, (n, v) in enumerate((("Tickets", t), ("People", p))): Y.put(d, at[1 + 2 * i], n, "SemiBold", s[1], T.TEXT); Y.put(d, at[2 + 2 * i], str(v), "ExtraBold", s[2], T.OK if ok else T.TEXT, "rs", tab=True)
    return solid(im)


def camera(page, L, kf, q, win, heads=0.0, trails=0.0, hud=1.0, edge=T.LINE, w=2, k=1.0, **kw):
    shadow(page, q, k); big = scene(kf, **kw); z = np.linalg.norm(q[1] - q[0]) / (win[2] - win[0]) / 2; wd = 5 if z > .4 else 4
    if heads > 0:
        for i in tracks(app(kf)).keys() | tracks(max(app(kf) - 1, 0)).keys():
            b = box(kf, i)
            if b is None: continue
            p = trail(kf, i) if trails > 0 else []
            for j in range(0, len(p) - 1, 3): lines(big, p_ := np.float32(p[j:j + 4]) * 2, F.AZURE, 3 / z, trails * (.3 + .55 * j / max(len(p) - 1, 1)))
            pts = np.float32([[b[0], b[1]], [b[2], b[1]], [b[2], b[3]], [b[0], b[3]]]) * 2; lines(big, pts, T.INK, wd / z + 3, .45 * heads, True); lines(big, pts, F.AZURE, wd / z, heads, True)
    to = put(page, big, [v * 2 for v in win], q, edge, w, k); a, b, c, d = q
    if hud > 0:
        paste(page, plate((("CAM 1", "Bold", T.TEXT), ("Gates", "SemiBold", T.TEXT_2)), 26), a[0] + 22, a[1] + 22, hud); p = plate(((B.clock(B.FR[app(kf)]["t"]), "Bold", T.TEXT),), 26); paste(page, p, b[0] - 22 - p.shape[1], b[1] + 22, hud)
        for (x, y), lane in zip(L.cards, B.LANE):
            s = state(kf, lane)
            if s[0] + s[1]:                                                 # each card keeps its place beside its own corner of the picture, also while that moves
                x0, y0, w0, h0 = L.cam; now, was = ((d, c), ((0, y0 + h0), (0, y0 + h0))) if L is Tall else ((a, b), ((0, 0), (0, 0))); i = lane == "lane2"
                paste(page, card(L, lane, *s), now[i][0] + x - (x0 + w0 if L is Tall else w0) * i - (0 if i or L is not Tall else x0), now[i][1] + y - was[i][1], hud)
    return to


# ---- shot 3: the layers ----
@lru_cache(None)
def heat(): return np.asarray(B.heat(FREEZE // 2))


PAIR = sorted((h for h in B.FR[FREEZE // 2]["heads"] if h[2] > 220), key=lambda h: h[2])       # lane 2's two, the front head first
cell = lambda h: ((h[1] + h[3]) / 2, (h[2] + h[4]) / 2, (h[4] - h[2]) * .85)


@lru_cache(None)
def crop(i):
    cx, cy, half = cell(PAIR[i]); u, v = B.up(cx, cy); z = 440 / (2 * half * B.K); im = cv2.warpAffine(clip(FREEZE), np.float64([[z, 0, 220 - u * z], [0, z, 220 - v * z]]), (440, 440), flags=cv2.INTER_CUBIC)
    w, h = ((PAIR[i][3] - PAIR[i][1]) * B.K * z / 2, (PAIR[i][4] - PAIR[i][2]) * B.K * z / 2); lines(im, [(220 - w, 220 - h), (220 + w, 220 - h), (220 + w, 220 + h), (220 - w, 220 + h)], F.AZURE, 8, 1, True); return im


def lift(page, im, frm, to_q, u, edge=T.HAZE, k=1.0):
    q = mixq(frm, to_q, ease(u)); shadow(page, q, u * k); put(page, im, (0, 0, im.shape[1], im.shape[0]), q, edge, 3, min(u * 4, 1) * k); return q


def beam(page, a, b, k):
    if k > 0: poly(page, [a[0], b[0], b[1], a[1]], T.TEXT, .11 * k); lines(page, [a[0], b[0]], T.TEXT, 2, .8 * k); lines(page, [a[1], b[1]], T.TEXT, 2, .8 * k)


def named(page, x, y, name, chip, what, k, mine=False, wrap=False):
    w = text(page, x, y, name, "Bold", 34, T.ACCENT if mine else T.TEXT, k=k); paste(page, plate(((chip, "Bold", T.TEXT),), 20, T.TEAL), x + w + 14, y - 30, k)
    for i, ln in enumerate(Y.balance(what, "SemiBold", 27, 470, 3) if wrap else [what]): text(page, x, y + 40 + 36 * i, ln, "SemiBold", 27, T.TEXT_2, k=k)


SQ = (B.OFF, 0, B.OFF + SH, SH)


def layers(page, L, u, k=1.0, pic=True):
    """The lanes and boxes are gone once the picture stands in the row: the model gets the bare frame. k: everything but the camera's picture fades with it."""
    zoom = ease(span(u, 0, .6)); q0 = mixq(quad(L.cam), tilt(L.pic), zoom)
    if pic: camera(page, L, FREEZE, q0, mixq(L.win, SQ, zoom), heads=1 - zoom, trails=1 - zoom, hud=1 - span(zoom, 0, .4), lane1=1 - span(zoom, 0, .7), lane2=1 - span(zoom, 0, .7), edge=T.HAZE if zoom > .5 else T.LINE)
    g = span(u, .65, 1.25); c = [span(u, 1.4 + .45 * i, 1.95 + .45 * i) for i in (0, 1)]; s = [span(u, 1.95 + .45 * i, 2.2 + .45 * i) for i in (0, 1)]
    for i, (a, n, chip, what) in enumerate(((span(u, .45, .7), "The picture", "GPU", "640 x 640 pixels"), (span(u, 1.0, 1.25), "YOLOX-S", "NPU", "a head score for every cell"), (span(u, 1.95, 2.2), "2 heads", "CPU", "each above the 0.35 limit"))): named(page, *L.words3[i], n, chip, what, a * k)
    if g <= 0: return
    p = tilt(L.pic); q = lift(page, heat(), p, tilt(L.grid), g, k=k); beam(page, (mixq(p[1], p[2], .01), mixq(p[1], p[2], .99)), (q[0], q[3]), span(g, .7, 1) * k)
    m = cv2.getPerspectiveTransform(np.float32([[0, 0], [640, 0], [640, 640], [0, 640]]), tilt(L.grid))
    for i, h in enumerate(PAIR):
        if c[i] <= 0: continue
        x, y, half = cell(h); src = cv2.perspectiveTransform(np.float32([[[x - half, y - half], [x + half, y - half], [x + half, y + half], [x - half, y + half]]]), m)[0]; lines(page, src, T.TEXT, 3, min(c[i] * 4, 1) * k, True)
        e = tilt(L.crops[i], .06); z = lift(page, crop(i), src, e, c[i], k=k)
        if L is Wide: beam(page, (src[1], src[2]), (z[0], z[3]), span(c[i], .7, 1) * k)
        a, y0, x0 = s[i] * k, L.crops[i][1], L.score; text(page, x0, y0 - 8, f"{h[0]:.2f}", "ExtraBold", 84, T.TEXT, k=a); text(page, x0 + 196, y0 - 8, "head", "SemiBold", 34, T.TEXT_2, k=a)
        poly(page, quad((x0, y0 + 22, L.bar, 22)), T.PETROL_LIT, a); lines(page, quad((x0, y0 + 22, L.bar, 22)), T.LINE, 2, a, True); poly(page, quad((x0, y0 + 22, L.bar * h[0], 22)), F.AZURE, a)
        x1 = x0 + L.bar * B.KEEP; poly(page, quad((x1 - 2, y0 + 12, 4, 42)), T.TEXT, a); text(page, x1, y0 + 84, f"{B.KEEP} needed", "Bold", 24, T.TEXT, "m", a)
    if L.total: a = span(u, 2.8, 3.1) * k; text(page, *L.total, "2 heads", "ExtraBold", 104, F.AZURE, k=a); text(page, L.total[0] + 445, L.total[1], "walking close together", "SemiBold", 40, T.TEXT_2, k=a)


# ---- shot 4: tickets against heads ----
@lru_cache(None)
def paper():
    im = Image.new("RGBA", (104, 72), rgb(T.TEXT) + (0,)); look.ticket(ImageDraw.Draw(im), 0, 0, 103, 70, ink=rgb(T.INK) + (0,)); return np.asarray(im)


@lru_cache(None)
def person():
    """The same sign for every head: the app knows totals, not who paid."""
    im = Image.new("RGB", (117, 117), rgb(T.PETROL_LIT)); d = ImageDraw.Draw(im); d.ellipse((35, 18, 81, 70), fill=F.AZURE); d.pieslice((14, 76, 102, 150), 180, 360, fill=F.AZURE); d.rectangle((0, 0, 116, 116), outline=F.AZURE, width=4); return np.asarray(im)


TAP = next(r for r in B.R["taps"] if r["lane"] == "lane2"); CROSS = [c for c in B.R["crossings"] if c["lane"] == "lane2"]; EV = json.loads(B.ALERT)


def compare(page, L, u, kf, k=1.0, pic=True):
    z = ease(span(u, 0, .5)); q = mixq(tilt(L.pic), quad(L.panel), z); win = mixq(SQ, L.pwin, z); hit = kf >= HIT; now = B.FR[app(kf)]["t"] if kf < HIT else EV["t"]
    if pic: to = camera(page, L, kf, q, win, heads=z, trails=z, hud=0, gate=z, lane1=0, lane2=z, red=span(u, U4, U4 + .15) if hit else 0, edge=T.ALERT if hit else T.LINE, w=4 if hit else 2)
    a = span(u, .4, .7) * k; l, r = L.time; X = lambda t: l + (r - l) * (t - 2) / 2; ya, yb = L.rows; named(page, *L.counter, "counter.py", "CPU", "counts each head as it crosses the line", a, True, L.wrap)
    for y, w in ((ya, "Ticket"), (yb, "Heads")): text(page, L.names4, y + 12, w, "Bold", 34, T.TEXT, k=a); lines(page, [(l, y), (r, y)], T.LINE, 3, a)
    b = span(u, .6, .9); x = X(TAP["seen"]); paste(page, paper(), x - 52, ya - 35 - 70 * (1 - ease(b)), b * k); text(page, x, ya + 78 if L is Wide else ya + 66, f"{TAP['seen']:.2f} s", "SemiBold", 27, T.TEXT_2, "m", b * k); text(page, x + 72, ya - 14, "simulated reader", "SemiBold", 24, T.TEXT_2, k=b * k)
    if .9 < u and not hit: lines(page, [(X(kf / 24), ya - 55), (X(kf / 24), yb + 100)], T.TEXT_2, 3, .7 * k)
    for i, c in enumerate(CROSS):                                           # it drops onto its time at the moment the app counts it
        since = u - film4(c["t"] * 24)
        if since < 0: continue
        put(page, person(), (0, 0, 117, 117), quad((X(c["t"]) - 58, yb - 58 - 50 * (1 - ease(since / .3)), 117, 117)), k=min(since / .15, 1) * k); text(page, X(c["t"]), yb + 100, f"{c['t']:.2f} s", "SemiBold", 27, T.TEXT_2, "m", span(since, .2, .4) * k)
    v = B.FR[app(kf)]["lanes"]["lane2"]
    for (x, y, w, h), n, word, col in zip(L.boxes, (v["tickets"], v["people"]), ("ticket", "person" if v["people"] == 1 else "people"), (T.TEXT, F.AZURE)):
        poly(page, quad((x, y, w, h)), T.PETROL_LIT, a); lines(page, quad((x, y, w, h)), T.LINE, 2, a, True); f = h / 232; b_ = a if word != "ticket" else min(a, b); nw = text(page, x + 36 * f, y + 178 * f, str(n), "ExtraBold", round(190 * f), col, k=b_); text(page, x + 66 * f + nw, y + 178 * f, word, "Bold", round(70 * f), T.TEXT, k=b_)
    named(page, *L.gates, "gates.py", "CPU", "waits 0.4 s for a late ticket, then sends the alert", span(u, film4(CROSS[1]["t"] * 24) + .2, film4(CROSS[1]["t"] * 24) + .5) * k, True, L.wrap)
    if hit:
        e = span(u, U4, U4 + .15) * k; x = X(EV["t"]); lines(page, [(x, ya - 55), (x, yb + 120 if L is Wide else yb + 75)], T.ALERT, 5, e); text(page, x, ya - 70, f"Alert {EV['t']:.2f} s", "Bold", 30, T.ALERT, "m", e)
        x0, y0, w0, h0 = L.boxes[0]; c = np.float32([(x0 + w0 + L.boxes[1][0]) / 2, y0 + h0 / 2]); s = 1.35 - .35 * ease(e); lay = page.copy()
        cv2.circle(lay, tuple(int(v * 16) for v in c), int(46 * s * 16), rgb(T.ALERT_FILL), -1, cv2.LINE_AA, 4); cv2.circle(lay, tuple(int(v * 16) for v in c), int(46 * s * 16), rgb(T.ALERT), 3, cv2.LINE_AA, 4)
        for d in (-10, 10): cv2.fillPoly(lay, [np.int32((quad((c[0] - 22, c[1] + d - 4, 44, 8))) * 16)], rgb(T.TEXT), cv2.LINE_AA, 4)
        lines(lay, [c + (-14, 26), c + (14, -26)], T.TEXT, 7); cv2.addWeighted(lay, e, page, 1 - e, 0, page)


# ---- shots 7 and 8: where it runs, what the station gets ----
@lru_cache(None)
def photo(L): return np.asarray(Image.open(B.ROOT / "images/board.jpg").convert("RGB").crop(L.photo_crop).resize(L.photo[2:], Image.LANCZOS))


@lru_cache(None)
def screens(which, w, h):
    """The station's desk and its counts, before and after the messages. Drawings."""
    if which == "desk-on": return np.asarray(B.desk(w, h))
    if which == "table-on": return np.asarray(B.table(w, h))
    im = Image.new("RGB", (w, h), T.PETROL); d = ImageDraw.Draw(im); k = w / (1000 if which == "desk-off" else 640); d.rectangle((0, 0, w, 96 * k), fill=T.INK); Y.put(d, (34 * k, 48 * k), "Station desk" if which == "desk-off" else "This clip", "Bold", round(40 * k), T.TEXT, "lm")
    if which == "desk-off": Y.put(d, (74 * k, 318 * k), "No alert", "ExtraBold", round(92 * k), T.TEXT); return np.asarray(im)
    for x, t in ((400, "Tickets"), (606, "People")): Y.put(d, (x * k, 162 * k), t, "SemiBold", round(32 * k), T.TEXT_2, "rs")
    for i, n in enumerate(B.NAME.values()): y = (262 + 118 * i) * k; d.line((34 * k, y - 78 * k, w - 34 * k, y - 78 * k), fill=T.LINE, width=2); Y.put(d, (34 * k, y), n, "Bold", round(44 * k), T.TEXT)
    return np.asarray(im)


def device(page, r, off, on, u, k, b=12, foot=None):
    x, y, w, h = r; q = quad((x - b, y - b, w + 2 * b, h + 2 * b)); shadow(page, q, k, 24)
    if foot: c, yb = x + w / 2, y + h + b; poly(page, [(c - foot * .28, yb), (c + foot * .28, yb), (c + foot * .34, yb + foot * .4), (c - foot * .34, yb + foot * .4)], (58, 65, 63), k); poly(page, quad((c - foot, yb + foot * .4, 2 * foot, 12)), (78, 87, 84), k)
    poly(page, q, (26, 30, 30), k); lines(page, q, (70, 78, 76), 2, k, True); im = off if u <= 0 else on if u >= 1 else cv2.addWeighted(off, 1 - u, on, u, 0); put(page, im, (0, 0, im.shape[1], im.shape[0]), quad(r), k=k)


def arrow(page, a, b, col, name, k):
    a, b = np.float32(a), np.float32(a) + (np.float32(b) - np.float32(a)) * ease(k); d = float(np.linalg.norm(b - a))
    if d < 26: return
    n = (b - a) / d; s = np.float32([-n[1], n[0]]); lines(page, [a, b - 20 * n], col, 6); poly(page, [b, b - 24 * n + 14 * s, b - 24 * n - 14 * s], col)
    if abs(n[0]) > .5: text(page, (a[0] + b[0]) / 2, a[1] - 24, name, "Bold", 26, T.TEXT, "m", k)
    else: text(page, a[0] + 24, (a[1] + b[1]) / 2 + 6, name, "Bold", 26, T.TEXT, "l", k)


def runs(page, L, u, kf):
    """The view widens; the parts come in the order a frame goes through them, 1 to 6."""
    z = ease(span(u, 0, .7)); q = mixq(quad(L.cam), quad(L.camera2), z); camera(page, L, kf, q, mixq(L.win, L.cwin2, z), heads=1, hud=1 - span(z, 0, .4))
    a = [span(u, *v) for v in ((.55, .8), (.95, 1.25), (3.2, 3.5), (.7, .95))]
    for (x, y), h, s, k in zip(L.heads7, ("Camera", "Dragonwing IQ-9075", "Station", "Ticket reader"), ("", "everything here runs on the board", "", "simulated"), a): text(page, x, y, h, "Bold", 36, T.TEXT, k=k); s and text(page, x, y + 38, s, "SemiBold", 25, T.TEXT_2, k=k)
    if a[3] > 0: x, y, w, h = L.reader; poly(page, quad(L.reader), T.PETROL_LIT, a[3]); lines(page, quad(L.reader), T.LINE, 2, a[3], True); put(page, np.dstack([paper()[..., :3]]), (0, 0, 104, 72), quad((0, 0, 1, 1)), k=0); big = cv2.resize(paper(), (160, 110), interpolation=cv2.INTER_CUBIC); paste(page, big, x + w / 2 - 80, y + (h - 176) / 2 + 12, a[3]); text(page, x + w / 2, y + h - 24, "Ticket in lane 2", "Bold", 27, T.TEXT, "m", a[3])
    if a[1] > 0: shadow(page, quad(L.photo), a[1]); put(page, photo(L), (0, 0, *L.photo[2:]), quad(L.photo), T.LINE, 2, a[1]); px = 36 if L is Wide else 30; paste(page, plate(((str(B.FPS), "ExtraBold", T.ACCENT), ("frames a second, from a file", "SemiBold", T.TEXT)), px), L.photo[0] + 18, L.photo[1] + 18, span(u, 1.3, 1.6))
    for i in (0, 1): arrow(page, *L.arrows[i][:2], T.INFO, L.arrows[i][2], span(u, 1.1 + .1 * i, 1.4 + .1 * i))
    cw, ch, gx, gy = L.card7
    for i, (n, s, c) in enumerate(B.STEPS):
        b, on = span(u, 1.5 + .28 * i, 1.75 + .28 * i), 1.5 + .28 * i; lit = span(u, on, on + .1) * (1 - span(u, on + .35, on + .7)); mine = n.endswith(".py"); x, y = L.steps[0] + (i % L.cols) * (cw + gx), L.steps[1] + (i // L.cols) * (ch + gy); r = quad((x, y, cw, ch))
        if b <= 0: continue
        poly(page, r, tuple(np.float32(T.PETROL_LIT) + (np.float32(T.TEAL) * 1.35 - np.float32(T.PETROL_LIT)) * lit), b); lines(page, r, T.INFO if lit > .5 else T.ACCENT if mine else T.LINE, 4 if lit > .5 else 2, b, True); t = 0 if L is Wide else -7
        text(page, x + 14, y + 40 + t, n, "Bold", 29, T.ACCENT if mine else T.TEXT, k=b); text(page, x + 14, y + 72 + 1.4 * t, s, "SemiBold", 22, T.TEXT_2, k=b); p = plate(((c, "Bold", T.TEXT),), 19, T.TEAL); yy = y + ch - 44 if L is Wide else y + ch - 36; paste(page, p, x + 14, yy, b); text(page, x + cw - 14, y + 40 + t, str(i + 1), "Bold", 27, T.TEXT_2, "r", b)
        if mine: text(page, x + 26 + p.shape[1], yy + 22, "my code", "SemiBold", 22, T.ACCENT, k=b)
    arrow(page, *L.arrows[2][:2], T.ALERT, L.arrows[2][2], span(u, 3.7, 4.0)); arrow(page, *L.arrows[3][:2], T.INFO, L.arrows[3][2], span(u, 4.2, 4.5))


def station(page, L, z, k, on):
    """The two screens. z: 0 small, beside the board; 1 filling the page."""
    for r, r2, name, a, a2, s, o in ((L.desk, L.desk2, "desk", L.names[0], L.names2[0], "Alert, over MQTT", on[0]), (L.table, L.table2, "table", L.names[1], L.names2[1], "Counts per lane", on[1])):
        w, h = r2[2:]; device(page, tuple(mixq(r, r2, z)), screens(name + "-off", w, h), screens(name + "-on", w, h), o, k, 10 + 9 * z, float(L.foot + 60 * z) if L.foot else None)
        if a: p = mixq(a, a2, z); text(page, *p, "Station desk" if name == "desk" and z < .5 else s, "SemiBold", round(26 + 6 * z), T.TEXT_2, "m", k if z < .02 or z > .98 else k * abs(1 - 2 * z))


# ---- the film ----
S = (2.6, 3.4, 5.0, 4.7, 3.0, 3.6, 5.4, 2.3)                                   # each shot's length in seconds
AT = [0.0, 0.0, *np.cumsum(S).tolist()]; LENGTH = AT[-1]                       # shot n runs from AT[n] to AT[n + 1]
U4 = 3.7                                                                      # in shot 4: the clip runs from .9 s to here, frame FREEZE to HIT
film4 = lambda k: .9 + (U4 - .9) * (k - FREEZE) / (HIT - FREEZE)
CAPS = [(-1, AT[2], "I built a counter for tickets and people"), (AT[2], AT[3], "YOLOX-S finds heads and my app follows them"), (AT[3], AT[4], "The model sees| 2 separate heads in lane 2"), (AT[4], AT[5], "My Python code compares heads and tickets"),
        (AT[5], AT[6], "The alert is for the lane, not for a person"), (AT[6], AT[7], "Also close, but| with 2 tickets: no alert"), (AT[7], AT[8], "Video stays on the board. Only numbers leave."), (AT[8], LENGTH + 9, "Staff get the lane and the counts, no picture")]


def ramp(t, *pts): return float(np.interp(t, [p[0] for p in pts], [p[1] for p in pts]))


def when(t):
    """The clip's frame at the film's second t. It may stand still, never go back."""
    n = next(i for i in range(8, 0, -1) if t >= AT[i]); u = t - AT[n]
    return {1: lambda: ramp(u, (0, 0), (S[0], 36)), 2: lambda: ramp(u, (0, 36), (S[1] - .5, 62.5), (S[1] - .2, FREEZE), (S[1], FREEZE)), 3: lambda: FREEZE, 4: lambda: ramp(u, (0, FREEZE), (.9, FREEZE), (U4, HIT), (S[3], HIT)),
            5: lambda: ramp(u, (0, HIT), (.4, HIT), (S[4], 118)), 6: lambda: ramp(u, (0, 118), (S[5], 154)), 7: lambda: ramp(t - AT[7], (0, 154), (S[6] + S[7], 190)), 8: lambda: ramp(t - AT[7], (0, 154), (S[6] + S[7], 190))}[n](), n, u


def hero(t):
    kf = min(t / Hero.slow * 24, Hero.end); page = np.zeros((Hero.H, Hero.W, 3), np.uint8); camera(page, Hero, kf, quad(Hero.cam), Hero.win, heads=1, trails=1, red=float(state(kf, "lane2")[2]), edge=None); im = Image.fromarray(page); T.paste_bug(im); return im


def frame(L, t):
    if L is Hero: return hero(t)
    page = ground(L).copy(); kf, n, u = when(t); full = quad(L.cam)
    if n == 1: camera(page, L, kf, full, L.win, shown=span(t, .3, 1.3))
    elif n == 2: camera(page, L, kf, full, L.win, heads=span(u, .1, .4), trails=span(u, .5, 1.0))
    elif n == 3: layers(page, L, u)
    elif n == 4:
        k = 1 - span(u, 0, .3)
        if k > 0: layers(page, L, 9, k, pic=False)
        compare(page, L, u, kf)
    elif n == 5:                                                            # the panel grows back to the camera's picture
        z = ease(span(u, 0, .45)); k = 1 - span(u, 0, .25)
        if k > 0: compare(page, L, 9, kf, k, pic=False)
        camera(page, L, kf, mixq(quad(L.panel), full, z), mixq(L.pwin, L.win, z), heads=1, hud=span(z, .7, 1), gate=1 - z, lane1=z, trails=1 - z, red=1, edge=T.ALERT, w=4)
        a = span(u, .6, .8); body = B.short(B.ALERT); head = (("MQTT", "Bold", T.INFO), ("faregate/event", "Bold", T.TEXT))
        i, j = body.index('"lane"'), body.index('"text"'); x, y, px = L.msg
        if L is Wide:                                                       # under the lane's card, where no head passes
            for n_, p in enumerate((head, ((body[:i].strip(), "SemiBold", T.TEXT),), ((body[i:j].strip(), "SemiBold", T.TEXT),), ((body[j:], "SemiBold", T.TEXT),))): p = plate(p, px); paste(page, p, x - p.shape[1], y + 43 * n_, a)
        else:
            for j, p in enumerate((head + ((body[:i].strip(), "SemiBold", T.TEXT),), ((body[i:], "SemiBold", T.TEXT),))): paste(page, plate(p, px), x, y + 50 * j, a)
    elif n == 6: camera(page, L, kf, full, L.win, heads=1, red=1 - span(u, 0, .2), edge=T.LINE)
    else:
        v = t - AT[8]; z = ease(span(v, 0, .7))
        if z < 1: runs(page, L, t - AT[7], kf)
        if z > 0: page = cv2.addWeighted(ground(L), min(z * 1.6, 1), page, 1 - min(z * 1.6, 1), 0)
        w = t - AT[7]; station(page, L, z, span(w, 3.2, 3.5), (span(w, 3.85, 4.0), span(w, 4.35, 4.5)))
    caption(page, L, t); im = Image.fromarray(page); T.paste_bug(im); return im


def main():
    what = sys.argv[1]
    if what == "masks":
        from cutout import Seg
        s = Seg(threads=4); np.savez_compressed(MASKS, m=np.stack([np.uint8(np.clip(s(cv2.imread(str(B.CAMF / f"{k + 1:04d}.png"))), 0, 1) * 255) for k in range(N)])); return
    if what == "clock":                                                     # over every frame, the joins included: taken from what camera() is really given
        seen = []; g = globals(); real = lambda page, L, kf, *x, **y: seen.append((B.FR[app(kf)]["t"], kf)); nothing = lambda *x, **y: 0
        g.update(camera=real, ground=lambda L: np.zeros((2, 2, 3), np.uint8), **{k: nothing for k in ("text", "paste", "lines", "poly", "put", "shadow", "caption", "station", "beam", "arrow", "named", "photo", "crop")}, lift=lambda page, im, frm, to_q, u, *x, **y: to_q, heat=nothing); T.paste_bug = nothing
        every = []
        for j in range(round(LENGTH * FPS)):
            frame(Wide, j / FPS); every.append(seen[-1])
        back = [round(j / FPS, 2) for j in range(1, len(every)) if every[j][0] < every[j - 1][0] or every[j][1] < every[j - 1][1] - 1e-9]; jump = max((every[j][1] - every[j - 1][1], round(j / FPS, 2)) for j in range(1, len(every)))
        print(f"{len(every)} frames, {LENGTH:.1f} s, camera clock {every[0][0]:.2f} to {every[-1][0]:.2f} s; goes back at: {back or 'never'}; largest step {jump[0]:.2f} clip frames, at {jump[1]} s"); sys.exit(bool(back))
    L = dict(wide=Wide, tall=Tall, hero=Hero)[sys.argv[2]]; load()
    if what == "still":
        out = Path(sys.argv[3]); out.mkdir(parents=True, exist_ok=True)
        for s in sys.argv[4:]: frame(L, float(s)).save(out / f"{L.name}-{float(s):05.2f}.jpg", quality=92)
        return
    total = round((Hero.end / 24 * Hero.slow + 1 if L is Hero else LENGTH) * FPS); i, n = (int(x) for x in sys.argv[sys.argv.index("--part") + 1].split("/")) if "--part" in sys.argv else (0, 1)
    p = subprocess.Popen([os.environ.get("FFMPEG", "ffmpeg"), "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{L.W}x{L.H}", "-r", str(FPS), "-i", "-", "-vf", "scale=out_color_matrix=bt709:out_range=tv", "-c:v", "libx264",
                          "-preset", "fast", "-crf", "12", "-pix_fmt", "yuv420p", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", sys.argv[3]], stdin=subprocess.PIPE)
    for j in range(total * i // n, total * (i + 1) // n): p.stdin.write(np.asarray(frame(L, j / FPS)).tobytes())
    p.stdin.close(); sys.exit(p.wait())


if __name__ == "__main__": main()
