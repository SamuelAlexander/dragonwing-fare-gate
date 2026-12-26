#!/usr/bin/env python3
"""Heads and ticket taps in, events out. The same code runs on a saved clip and on the live pipeline.

    python3 -m app.replay --lanes LANES.json --heads DET.jsonl --taps TAPS.jsonl --fps 12 > events.jsonl        (--text: lines to read)

LANES.json: {"lanes": [{"name", "line": [[x1, y1], [x2, y2]], "out": [x, y]}]} in detection pixels; the line is the gate line
lifted to head height, `out` any point on the far side of it. DET.jsonl: scripts/detect.py. TAPS.jsonl: {"t", "lane"} a line.
"""
import argparse, json, sys
from .counter import LaneCounter, Settings
from .gates import Gates, Rules


class App:
    def __init__(self, lanes, settings=Settings(), rules=Rules()):
        self.count = {l["name"]: LaneCounter(l["line"], l["out"], settings) for l in lanes}; self.gates = Gates(list(self.count), rules); self.last = None

    def tap(self, lane, t): return self.gates.tap(lane, t)

    def frame(self, f, t, heads):
        """heads: [(score, x1, y1, x2, y2)] of one frame at time t. Returns the events that became known."""
        out = []; step = t - self.last if self.last is not None else 0.0; self.last = t
        for name, c in self.count.items():
            for track, way, _ in c.update(f, heads): out += self.gates.cross(name, t, way, track, at=t - c.ago.get(track, 0.0) * step)
        return out + self.gates.tick(t)


def replay(app, frames, taps, fps, tail_s=12.0):
    """frames: iterable of (frame number, heads). Taps are fed in at their own time. Returns every event."""
    todo = sorted(taps, key=lambda r: r["t"]); out = []; t = 0.0
    def feed(t):
        got = []
        while todo and todo[0]["t"] <= t: r = todo.pop(0); got += app.tap(r["lane"], r["t"])
        return got
    for f, heads in frames: t = f / fps; out += feed(t) + app.frame(f, t, heads)
    for k in range(int(tail_s * fps)): t += 1 / fps; out += feed(t) + app.gates.tick(t)      # let the last passes end
    return out


def read(path, kind="head"):
    for l in open(path):
        r = json.loads(l); yield r["f"], [tuple(b[1:]) for b in r["d"] if b[0] == kind]


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--lanes", required=True); ap.add_argument("--heads", required=True); ap.add_argument("--taps", required=True)
    ap.add_argument("--fps", type=float, required=True); ap.add_argument("--text", action="store_true"); a = ap.parse_args()
    app = App(json.load(open(a.lanes))["lanes"])
    for e in replay(app, read(a.heads), [json.loads(l) for l in open(a.taps)], a.fps): print(f"{e['t']:7.2f} s  {e['event']}: {e['text']} ({e['lane']})" if a.text else json.dumps(e))
