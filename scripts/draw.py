#!/usr/bin/env python3
"""Draw what the app saw and said on the clip, off-screen: head boxes, gate lines, zones and one live count above each lane.

    uv run --with pillow --with numpy --with fonttools --with opencv-python-headless scripts/draw.py CLIP LANES.json TAPS.jsonl APP_OUT_DIR OUT.mp4 [--wall STILL.jpg] [--still SECONDS OUT.jpg] [--stills-only]

The boxes are the app's own (APP_OUT_DIR/heads.jsonl). The counts come from replaying them through the same app code, and the script stops if
that replay's lane events differ from APP_OUT_DIR/events.jsonl (lane, order, tickets, people; times to one frame), so a number on the picture is never one the app did not have at that moment.
--wall: a still of the same camera without the renderer's big label. Its wall covers that label (nobody walks behind it), and the tiny one goes bottom left.
"""
import argparse, json, multiprocessing as mp, os, pathlib, subprocess, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1])); sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent)); sys.path.insert(0, os.path.expanduser("~/Projects/studio/brand"))
import fine as F, tokens as T, typo as Y
from app.replay import App, read
from app.zone import Zone
from tiny import tiny
SIZE, DET, HOLD = 1080, 640, 1.5            # output px, detection px, seconds a finished pass keeps its count on the picture


def states(lanes, zones, frames, taps, fps):
    """One entry a frame: per lane (tickets, people, alert, time of the alert), and the zones with someone in them."""
    app = App(lanes); Z = [Zone(z["name"], z["poly"]) for z in zones]; todo = sorted(taps, key=lambda r: r["t"]); S, ev, hold = [], [], {}
    for f, heads in frames:
        t = f / fps; new = []
        while todo and todo[0]["t"] <= t: r = todo.pop(0); new += app.tap(r["lane"], r["t"])
        new += app.frame(f, t, heads); ev += new
        for e in new:
            if e["event"] == "mismatch": hold[e["lane"], "alert"] = t
            if e["event"] == "pass": hold[e["lane"]] = (e["tickets"], e["people"], e["extra"] > 0, hold.pop((e["lane"], "alert"), None), t + HOLD)
        s = {}
        for k, p in app.gates.now.items():
            if p: s[k] = (p.tickets, p.people, p.said > 0, hold.get((k, "alert")))
            elif k in hold and t < hold[k][4]: s[k] = hold[k][:4]
        for z in Z: z.update(t, heads)
        S.append({"lanes": s, "zones": [z.name for z in Z if z.on], "heads": heads})
    return S, ev


def draw(job):
    img, s, lanes, zones, note = job; k = SIZE / DET; o = F.Overlay(Image.fromarray(img).resize((SIZE, SIZE), Image.LANCZOS), s=SIZE / 1200)
    for z in zones: o.zone([(x * k, y * k) for x, y in z["poly"]], F.ALERT if z["name"] in s["zones"] else F.ZONE)
    newest = max((v[3] for v in s["lanes"].values() if v[2]), default=None)
    for l in lanes: a, b = l["line"]; o.count_line((a[0] * k, a[1] * k), (b[0] * k, b[1] * k), F.ALERT if s["lanes"].get(l["name"], (0, 0, False))[2] else F.ZONE)
    for p, x1, y1, x2, y2 in s["heads"]:
        if p >= 0.35: o.box((x1 * k, y1 * k, (x2 - x1) * k, (y2 - y1) * k))
    im = o.render(); d = ImageDraw.Draw(im); w, h, y = 300, 132, 56
    for i, l in enumerate(sorted(lanes, key=lambda l: l["line"][0][0])):                       # a fixed row above the lanes, so nothing jumps
        n, m, bad, at = s["lanes"].get(l["name"], (0, 0, False, None)); x = SIZE * (2 * i + 1) / (2 * len(lanes)); solid = bad and at == newest
        d.rectangle((x - w / 2, y, x + w / 2, y + h), fill=T.ALERT_FILL if solid else T.INK, outline=T.ALERT if bad else None, width=3)
        Y.put(d, (x, y + 50), f"{n} ticket{'' if n == 1 else 's'}", "SemiBold", 36, T.TEXT if n or m else T.TEXT_2, anchor="ms")
        Y.put(d, (x, y + 108), f"{m} {'person' if m == 1 else 'people'}", "ExtraBold" if bad else "SemiBold", 50 if bad else 36, T.TEXT if n or m else T.TEXT_2, anchor="ms")
    for z in zones:                                                                            # the zone's name on a plate at the right wall, level with the zone
        if z["name"] in s["zones"]:
            yz = min(q[1] for q in z["poly"]) * k; d.rectangle((SIZE - 28 - 330, yz - 62, SIZE - 28, yz - 10), fill=T.INK, outline=T.ALERT, width=2)
            Y.put(d, (SIZE - 28 - 165, yz - 25), f"Someone in: {z['name']}", "SemiBold", 27, T.TEXT, anchor="ms")
    if note: tiny(im, note, 17)          # 10 px once the GIF is 640 wide
    return np.asarray(im)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); [ap.add_argument(x) for x in ("clip", "lanes", "taps", "app", "out")]
    ap.add_argument("--note", default="", help="a tiny label bottom left; rendered clips already carry a big one, see --wall"); ap.add_argument("--wall"); ap.add_argument("--still", nargs=2, action="append", default=[]); ap.add_argument("--stills-only", action="store_true"); ap.add_argument("--span", nargs=2, type=float, metavar=("FROM", "TO"), help="draw only these seconds; the replay is still checked in full"); a = ap.parse_args()
    cfg = json.load(open(a.lanes)); q = json.loads(subprocess.check_output(["ffprobe", "-v", "error", "-select_streams", "v", "-show_entries", "stream=width,height,r_frame_rate", "-of", "json", a.clip]))["streams"][0]
    W, H, fps = q["width"], q["height"], eval("/".join(q["r_frame_rate"].split("/")))
    raw = subprocess.check_output(["ffmpeg", "-v", "error", "-i", a.clip, "-f", "rawvideo", "-pix_fmt", "rgb24", "-"]); V = np.frombuffer(raw, np.uint8).reshape(-1, H, W, 3)
    if a.wall:          # 960 px clips: the label's box is x 10 to 316, y 9 to 43; the edge of the cover fades over 4 px
        cover = np.asarray(Image.open(a.wall).convert("RGB").resize((W, H), Image.LANCZOS)).astype(np.float32); m = np.zeros((H, W), np.uint8); m[:46, 2:324] = 255
        m = np.asarray(Image.fromarray(m).filter(ImageFilter.GaussianBlur(1.5))).astype(np.float32)[:56, :340, None] / 255; m[7:45, 8:318] = 1
        ring = np.s_[47:55, 4:320]; cover += V[::12][(slice(None), *ring)].mean((0, 1, 2)) - cover[ring].mean((0, 1))      # the clip's color, from the wall just under the label
        V = V.copy(); V[:, :56, :340] = np.stack([(v[:56, :340] * (1 - m) + cover[:56, :340] * m).round() for v in V]).astype(np.uint8); a.note = a.note or "Synthetic scene"
    frames = list(read(pathlib.Path(a.app) / "heads.jsonl")); assert len(frames) == len(V), (len(frames), len(V))
    S, ev = states(cfg["lanes"], cfg.get("zones", []), frames, [json.loads(l) for l in open(a.taps)], fps)
    key = lambda e: (e["event"], e["lane"], e["tickets"], e["people"], round(e["t"], 2)) if "tickets" in e else (e["event"], e["lane"], round(e["t"], 2))
    said = [key(e) for e in map(json.loads, open(pathlib.Path(a.app) / "events.jsonl")) if "lane" in e and e["t"] <= frames[-1][0] / fps]
    per = lambda K: {l["name"]: [k for k in K if k[1] == l["name"]] for l in cfg["lanes"]}; A, B = per([key(e) for e in ev]), per(said)      # lane, order, tickets and people must be equal; a time may be a frame off
    same = all(len(A[n]) == len(B[n]) and all(x[:-1] == y[:-1] and abs(x[-1] - y[-1]) <= 1 / fps + .011 for x, y in zip(A[n], B[n])) for n in A)
    late = sum(x[-1] != y[-1] for n in A for x, y in zip(A[n], B[n])); late and print(f"{late} event(s) one frame apart from the app: a tie at a time limit")
    if not same: sys.exit(f"the replay and the app differ:\n{[key(e) for e in ev]}\n{said}")
    still = {round(float(t) * fps): p for t, p in a.still}; shade = T.BugShade(); job = lambda f: (V[f], S[f], cfg["lanes"], cfg.get("zones", []), a.note)
    span = range(len(V)) if not a.span else range(round(a.span[0] * fps), min(round(a.span[1] * fps), len(V)))
    if a.stills_only:                                                                          # a quick look at the layout, a second or two a picture
        for f, p in still.items(): im = Image.fromarray(draw(job(f))); im = T.paste_bug(im) or im; im.convert("RGB").save(p, quality=92)
        sys.exit(0)
    ff = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{SIZE}x{SIZE}", "-r", str(fps), "-i", "-", "-c:v", "libx264", "-crf", "16", "-pix_fmt", "yuv420p", "-movflags", "+faststart", a.out], stdin=subprocess.PIPE)
    with mp.get_context("spawn").Pool(4) as pool:
        for f, im in enumerate(pool.imap(draw, map(job, span), chunksize=8)):
            im = Image.fromarray(im); r = T.paste_bug(im, colour=shade(im)); im = r if r is not None else im
            ff.stdin.write(np.asarray(im.convert("RGB")).tobytes())
            if f in still: im.convert("RGB").save(still[f], quality=92)
    ff.stdin.close(); print(a.out, f"{len(V)} frames, the replay matches the app's {len(said)} lane events", "" if ff.wait() == 0 else "FFMPEG FAILED")
