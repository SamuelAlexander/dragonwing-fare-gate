import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from app.gates import Gates, Rules


def play(steps, end=30.0, **rules):
    """steps: (time, "tap") or (time, "in" | "back", track, height). Ticks every 0.1 s, as a video does."""
    g = Gates(["1"], Rules(**rules)); out = []; todo = sorted(steps, key=lambda s: s[0]); t = 0.0
    while t < end:
        while todo and todo[0][0] <= t:
            s = todo.pop(0); out += g.tap("1", s[0]) if s[1] == "tap" else g.cross("1", s[0], s[1], *s[2:])
        out += g.tick(t); t = round(t + 0.1, 1)
    return g, out


def kinds(out): return [e["event"] for e in out]


def test_one_ticket_one_person():
    _, o = play([(1, "tap"), (2, "in", 1)]); assert kinds(o) == ["pass"] and o[0]["text"] == "1 ticket, 1 person"


def test_one_ticket_two_people():
    _, o = play([(1, "tap"), (2, "in", 1), (2.5, "in", 2)])
    assert kinds(o) == ["mismatch", "pass"] and o[0]["text"] == "1 ticket, 2 people" and 2.9 <= o[0]["t"] <= 3.0


def test_nothing_is_said_before_the_second_person_crosses():
    g = Gates(["1"]); g.tap("1", 1); g.cross("1", 2, "in", 1); assert g.tick(2.4) == [] and g.now["1"].people == 1


def test_three_people_are_reported_as_they_come():
    _, o = play([(1, "tap"), (2, "in", 1), (2.5, "in", 2), (3.2, "in", 3)]); assert [e["people"] for e in o if e["event"] == "mismatch"] == [2, 3]


def test_queue_where_everyone_pays():
    _, o = play([s for i in range(5) for s in ((1 + i * .8, "tap"), (1.7 + i * .8, "in", i))]); assert "mismatch" not in kinds(o)


def test_follower_inside_a_paying_queue():
    _, o = play([(1, "tap"), (2, "in", 1), (2.4, "in", 2), (2.6, "tap"), (3.2, "in", 3)])
    m = [e for e in o if e["event"] == "mismatch"]; assert len(m) == 1 and (m[0]["tickets"], m[0]["people"]) == (2, 3)


def test_slow_ticket_message():
    _, o = play([(2, "in", 1), (2.3, "tap")]); assert kinds(o) == ["pass"]


def test_no_ticket_at_all():
    _, o = play([(2, "in", 1)]); assert o[0]["text"] == "0 tickets, 1 person"


def test_tap_and_walk_away_runs_out():
    _, o = play([(1, "tap"), (15, "in", 1)]); assert kinds(o) == ["pass", "mismatch", "pass"] and o[0]["people"] == 0


def test_step_back_and_go_again_is_one_person():
    _, o = play([(1, "tap"), (2, "in", 1), (2.2, "back", 1), (3, "in", 1)]); assert kinds(o) == ["pass"] and o[0]["people"] == 1


def test_wrong_way():
    g, o = play([(2, "back", 7)]); assert kinds(o) == ["wrong_way"] and g.table()[0]["people"] == 0


def test_child_with_an_adult():
    s = [(1, "tap"), (2, "in", 1, 1.7), (2.4, "in", 2, 1.1)]
    _, o = play(s, child_m=1.3); assert kinds(o) == ["pass"] and (o[0]["people"], o[0]["children"]) == (2, 1)
    _, o = play(s); assert kinds(o) == ["mismatch", "pass"]            # with the rule off


def test_lanes_do_not_mix():
    g = Gates(["1", "2"]); g.tap("1", 1); g.cross("1", 2, "in", 1); g.cross("2", 2.1, "in", 2)
    assert [(e["lane"], e["text"]) for e in g.tick(3)] == [("2", "0 tickets, 1 person")]


def test_hour_table():
    g, _ = play([(1, "tap"), (2, "in", 1), (2.5, "in", 2)]); r = g.table()[0]
    assert (r["tickets"], r["people"], r["extra"], r["passes"]) == (1, 2, 1, 1)


def test_next_passenger_starts_a_new_pass():
    _, o = play([(1, "tap"), (2, "in", 1), (2.45, "in", 2), (3.2, "tap"), (4, "in", 3)])
    assert [e["text"] for e in o if e["event"] == "pass"] == ["1 ticket, 2 people", "1 ticket, 1 person"]


def test_a_tap_does_not_end_a_pass_that_is_not_reported_yet():
    _, o = play([(1, "tap"), (2, "in", 1), (2.5, "in", 2), (2.8, "tap"), (3.5, "in", 3)]); assert sum(e["extra"] for e in o if e["event"] == "pass") == 1
