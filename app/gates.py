"""Match tickets to people, one gate lane at a time. Plain Python: no video, model or network code.

Two things come in: a ticket tap (lane, time) and a head that crossed the gate line (lane, time, direction, track).
What comes out is a fact, "1 ticket, 2 people". It says a pass does not match its tickets, not who did wrong.

A pass starts with a tap or a crossing in a quiet lane and ends when the lane has been quiet for a while. Counting taps and
not gate openings matters: gates stay open between two paying people in a queue, so openings would accuse the second one.
"""
from __future__ import annotations
from dataclasses import dataclass, field, asdict


@dataclass
class Rules:
    late_s: float = 0.4        # wait this long for a slow ticket message before saying that one is missing
    clear_s: float = 1.5       # a lane this long without a crossing has finished its pass
    split_s: float = 0.6       # a tap this long after the last crossing starts the next pass, if every ticket so far was used
    valid_s: float = 10.0      # a tap nobody walked through on runs out
    child_m: float = 0.0       # people shorter than this need no ticket; 0 turns the rule off (a crouching adult also passes)


@dataclass
class Pass:
    lane: str
    start: float
    tickets: int = 0
    people: int = 0            # everyone who crossed, children too
    children: int = 0
    last: float = 0.0          # time of the last tap or crossing
    said: int = 0              # people without a ticket already reported
    short_since: float | None = None
    tracks: dict = field(default_factory=dict)      # track id -> is a child

    @property
    def extra(self): return max(self.people - self.children - self.tickets, 0)


def words(n, one, many): return f"{n} {one if n == 1 else many}"


class Gates:
    def __init__(self, lanes, rules: Rules = Rules()):
        self.r = rules; self.now: dict[str, Pass | None] = {k: None for k in lanes}; self.hours: dict = {}; self.t = 0.0
        self.before: dict[str, Pass] = {}      # the pass that a new tap closed, in case one of its people is counted late

    def _open(self, lane, t):
        if self.now[lane] is None: self.now[lane] = Pass(lane, t, last=t)
        return self.now[lane]

    def _hour(self, lane, t):
        return self.hours.setdefault((int(t // 3600), lane), {"tickets": 0, "people": 0, "extra": 0, "wrong_way": 0, "passes": 0})

    def tap(self, lane, t):
        out = self.tick(t); p = self.now[lane]
        if p and p.people - p.children >= p.tickets and p.extra == p.said and t - p.last >= self.r.split_s: out.append(self._end(p, t)); self.before[lane] = p
        p = self._open(lane, t); p.tickets += 1; p.last = t; self._hour(lane, t)["tickets"] += 1
        if not p.extra: p.short_since = None
        return out

    def cross(self, lane, t, way="in", track=None, height_m=None, at=None):
        """t: now. at: when the head really crossed, if it is counted late because it was hidden."""
        out = self.tick(t); p = self.now[lane]; b = self.before.get(lane)
        if way == "in" and at is not None and b and p and at < p.start and at - b.last < self.r.clear_s:      # they went through before the ticket that opened this pass
            b.people += 1; self._hour(lane, t)["people"] += 1
            if track is not None: b.tracks[track] = False
            if b.extra > b.said: self._hour(lane, t)["extra"] += b.extra - b.said; b.said = b.extra; out.append(self._say("mismatch", b, t))
            return out
        if way == "back":
            if b and track in b.tracks: b.tracks.pop(track); b.people -= 1; self._hour(lane, t)["people"] -= 1; return out
            if p and track in p.tracks:                         # stepped back out: undo, or they would count twice
                p.children -= p.tracks.pop(track); p.people -= 1; p.last = t; self._hour(lane, t)["people"] -= 1
                if not p.extra: p.short_since = None
                return out
            self._hour(lane, t)["wrong_way"] += 1
            return out + [{"event": "wrong_way", "lane": lane, "t": t, "text": "Wrong way"}]
        p = self._open(lane, t); child = height_m is not None and height_m < self.r.child_m
        when = t if at is None else min(at, t); p.last = max(p.last, when); p.people += 1; p.children += child; self._hour(lane, t)["people"] += 1
        if track is not None: p.tracks[track] = child
        if p.extra and p.short_since is None: p.short_since = when
        return out

    def tick(self, t):
        """Move the clock. Returns what became known: people without a ticket, and passes that ended."""
        self.t = max(self.t, t); out = []
        for lane, p in self.now.items():
            if p is None: continue
            if p.extra > p.said and p.short_since is not None and t - p.short_since >= self.r.late_s:
                self._hour(lane, t)["extra"] += p.extra - p.said; p.said = p.extra; out.append(self._say("mismatch", p, t))
            waiting = p.people - p.children < p.tickets         # someone tapped and has not walked through yet
            if t - p.last >= (self.r.valid_s if waiting else self.r.clear_s):
                out.append(self._end(p, t))
        return out

    def _end(self, p, t):
        self._hour(p.lane, t)["passes"] += 1; self.now[p.lane] = None; return self._say("pass", p, t)

    def _say(self, event, p, t):
        return {"event": event, "lane": p.lane, "t": round(t, 3), "start": round(p.start, 3), "tickets": p.tickets, "people": p.people,
                "children": p.children, "extra": p.extra, "text": f"{words(p.tickets, 'ticket', 'tickets')}, {words(p.people, 'person', 'people')}"}

    def table(self):
        """Totals for each hour and lane. No person appears in it."""
        return [{"hour": h, "lane": k, **v} for (h, k), v in sorted(self.hours.items())]
