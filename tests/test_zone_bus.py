import json
from app.bus import Bus
from app.zone import Zone, inside
SQ = [(0, 0), (100, 0), (100, 100), (0, 100)]
head = lambda x, y, p=0.9: (p, x - 10, y - 13, x + 10, y + 13)


def run(z, rows): return [e for t, h in rows for e in z.update(t, h)]


def test_inside(): assert inside(50, 50, SQ) and not inside(150, 50, SQ) and not inside(50, -1, SQ)


def test_enter_then_clear():
    e = run(Zone("Staff only", SQ), [(i / 10, [head(50, 50)] if 5 <= i < 20 else []) for i in range(40)])
    assert [x["event"] for x in e] == ["zone_enter", "zone_clear"] and e[0]["text"] == "1 person in Staff only" and abs(e[0]["t"] - 1.0) < .01


def test_one_wrong_detection_says_nothing(): assert run(Zone("z", SQ), [(i / 10, [head(50, 50)] if i == 5 else []) for i in range(40)]) == []
def test_passing_by_outside_says_nothing(): assert run(Zone("z", SQ), [(i / 10, [head(160, 50)]) for i in range(40)]) == []
def test_weak_heads_do_not_count(): assert run(Zone("z", SQ), [(i / 10, [head(50, 50, .2)]) for i in range(40)]) == []


def test_a_short_gap_is_one_visit():
    e = run(Zone("z", SQ), [(i / 10, [] if i in (12, 13, 14) else [head(50, 50)]) for i in range(30)]); assert [x["event"] for x in e] == ["zone_enter"]


class Fake:
    def __init__(self): self.sent = []
    def publish(self, topic, payload, qos=0, retain=False): self.sent.append((topic, json.loads(payload), retain))


def test_bus_taps_and_broken_messages():
    b = Bus(client=Fake())
    for m in (b'{"lane": "lane1"}', b"garbage", b"[1]", b'{"x": 1}', b'{"lane": "lane2"}'): b.got(m)
    assert b.taps() == ["lane1", "lane2"] and b.taps() == [] and b.bad == 3


def test_bus_sends():
    b = Bus(client=Fake()); b.event({"event": "mismatch"}); b.counts([{"hour": 0}])
    assert b.c.sent == [("faregate/event", {"event": "mismatch"}, False), ("faregate/counts", [{"hour": 0}], True)]
