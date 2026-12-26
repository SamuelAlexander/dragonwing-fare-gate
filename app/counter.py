"""Count the people who go through a gate lane, from head points over the whole pass.

A head is followed from frame to frame. It counts once when its track goes from the entry side of the lane's line
to the exit side, with a dead band around the line so a head that wobbles on it can't count twice. The feet are never
used: from most cameras the follower's feet are hidden behind the leader. Plain Python, no video or model code.
"""
from __future__ import annotations
from dataclasses import dataclass, field
import math


@dataclass
class Settings:
    enter: float = 0.35      # score that starts a track
    keep: float = 0.15       # score that can continue one
    reach: float = 0.9       # how far a head may move between frames, in head widths
    lost: int = 6            # frames a track survives unseen
    min_hits: int = 4        # sightings before a track may count; 3 let a wrong box on a shoulder through
    dead: float = 0.35       # half of the dead band round the line, in head widths
    coast: int = 9           # a head hidden this many frames counts if its last speed carries it over the line; 0 is off


@dataclass
class Track:
    id: int
    x: float
    y: float
    w: float
    hits: int = 1
    miss: int = 0
    vx: float = 0.0
    vy: float = 0.0
    side: int = 0            # -1 entry side, +1 exit side, 0 not yet clear of the line
    first: int = 0
    born: float = 0.0        # distance past the line at the first sighting, in pixels
    counted: bool = False
    path: list = field(default_factory=list)


class LaneCounter:
    """line: ((x1, y1), (x2, y2)) in pixels. `out` is a point on the exit side."""

    def __init__(self, line, out, s: Settings = Settings()):
        (x1, y1), (x2, y2) = line
        n = math.hypot(x2 - x1, y2 - y1)
        self.p, self.u, self.len, self.s = (x1, y1), ((x2 - x1) / n, (y2 - y1) / n), n, s
        self.nx, self.ny = -self.u[1], self.u[0]
        if (out[0] - x1) * self.nx + (out[1] - y1) * self.ny < 0:
            self.nx, self.ny = -self.nx, -self.ny
        self.tracks: list[Track] = []; self.next = 1; self.count = 0; self.back = 0
        self.ago: dict[int, float] = {}      # track id -> how many frames ago it really crossed, for a count that comes late

    def off(self, x, y):
        return (x - self.p[0]) * self.nx + (y - self.p[1]) * self.ny

    def along(self, x, y):
        return ((x - self.p[0]) * self.u[0] + (y - self.p[1]) * self.u[1]) / self.len

    def update(self, f, heads):
        """heads: [(score, x1, y1, x2, y2)]. Returns this frame's crossings, [(track id, "in" | "back", along)]."""
        s, ev = self.s, []; self.ago = {}
        h = [((a + c) / 2, (b + d) / 2, c - a, p) for p, a, b, c, d in heads if p >= s.keep]
        pairs = []
        for i, t in enumerate(self.tracks):
            k = t.miss + 1
            for j, (x, y, w, p) in enumerate(h):
                d = math.hypot(x - t.x - t.vx * k, y - t.y - t.vy * k) / max(t.w, w)
                if d < s.reach * (1 + 0.3 * t.miss): pairs.append((d, i, j))
        ui, uj = set(), set()
        for d, i, j in sorted(pairs):
            if i in ui or j in uj: continue
            ui.add(i); uj.add(j); t = self.tracks[i]; x, y, w, p = h[j]; k = t.miss + 1
            t.vx, t.vy = 0.6 * t.vx + 0.4 * (x - t.x) / k, 0.6 * t.vy + 0.4 * (y - t.y) / k
            t.x, t.y, t.w, t.hits, t.miss = x, y, 0.8 * t.w + 0.2 * w, t.hits + 1, 0
        for i, t in enumerate(self.tracks):
            if i not in ui: t.miss += 1
            if t.miss and t.miss == s.coast and self.hidden(t): ev.append(self.cross(t, 1))
        self.tracks = [t for t in self.tracks if t.miss <= (max(s.lost, s.coast) if t.hits >= s.min_hits else s.lost)]
        for j, (x, y, w, p) in enumerate(h):
            if j in uj or p < s.enter: continue
            if any(math.hypot(x - t.x, y - t.y) < 0.5 * max(t.w, w) for t in self.tracks if t.miss == 0): continue
            self.tracks.append(Track(self.next, x, y, w, first=f, born=self.off(x, y))); self.next += 1
        for t in self.tracks:
            if t.miss: continue
            t.path.append((f, round(t.x, 1), round(t.y, 1)))
            o, a = self.off(t.x, t.y), self.along(t.x, t.y); band = s.dead * t.w
            side = 1 if o > band else -1 if o < -band else 0
            if t.side == 0 and side > 0 and not t.counted and t.born <= band and o - t.born < t.w: side = 0      # first seen on the line: wait until it has clearly moved on
            if side and t.hits >= s.min_hits and -0.15 <= a <= 1.15 and ((t.side and side != t.side) or (t.side == 0 and side > 0 and t.born <= band)):
                if t.side == 0: self.ago[t.id] = f - t.first                        # first seen on the line
                ev.append(self.cross(t, side, a))
            if side and (t.hits >= s.min_hits or t.side == 0 and t.born > band or side < 0): t.side = side      # too few sightings yet: decide later
        return ev

    def cross(self, t, side, a=None):
        if a is None: a = self.along(t.x + t.vx * t.miss, t.y + t.vy * t.miss)
        if side > 0: self.count += 1; t.counted = True
        else: self.back += 1; t.counted = False
        t.side = side; return t.id, "in" if side > 0 else "back", round(a, 3)

    def hidden(self, t):
        """A head last seen before the line, for example covered by a taller person right behind. Did it go through?"""
        x, y = t.x + t.vx * t.miss, t.y + t.vy * t.miss
        if t.side >= 0 or t.hits < self.s.min_hits or self.off(x, y) <= self.s.dead * t.w or not -0.15 <= self.along(x, y) <= 1.15: return False
        since = max(p[0] for p in t.path) if t.path else 0                 # a new track that took over from it already counted
        if any(o.counted and o.first > since and o.born > self.off(t.x, t.y) for o in self.tracks if o is not t): return False
        speed = t.vx * self.nx + t.vy * self.ny; self.ago[t.id] = max(t.miss + self.off(t.x, t.y) / speed, 0.0); return True
