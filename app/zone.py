"""An area nobody should enter, such as a staff door or a closed platform. Plain Python: no video, model or network code.

The area is drawn on the floor and lifted to head height, like the gate lines, because feet are often hidden. It says that
someone is in there and how many, not who. A short time limit keeps one wrong detection from raising an event.
"""
from __future__ import annotations


def inside(x, y, poly):
    hit = False; j = len(poly) - 1
    for i in range(len(poly)):
        (x1, y1), (x2, y2) = poly[i], poly[j]; j = i
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1: hit = not hit
    return hit


class Zone:
    def __init__(self, name, poly, stay_s=0.5, clear_s=1.0, score=0.35):
        self.name, self.poly, self.stay_s, self.clear_s, self.score = name, poly, stay_s, clear_s, score
        self.since = self.seen = None; self.on = False; self.people = 0

    def update(self, t, heads):
        """heads: [(score, x1, y1, x2, y2)]. Returns the events that became known."""
        n = sum(p >= self.score and inside((a + c) / 2, (b + d) / 2, self.poly) for p, a, b, c, d in heads); out = []
        if n:
            if self.since is None: self.since = t
            self.seen = t; self.people = max(self.people, n) if self.on else n
            if not self.on and t - self.since >= self.stay_s: self.on = True; out.append(self._say("zone_enter", t))
        elif self.since is not None and (t - self.seen >= self.clear_s or (not self.on and t - self.seen >= self.stay_s)):
            if self.on: out.append(self._say("zone_clear", t))
            self.since = self.seen = None; self.on = False; self.people = 0
        return out

    def _say(self, event, t):
        w = f"{self.people} {'person' if self.people == 1 else 'people'}"
        return {"event": event, "zone": self.name, "t": round(t, 3), "people": self.people, "text": f"{w} in {self.name}" if event == "zone_enter" else f"{self.name} clear"}
