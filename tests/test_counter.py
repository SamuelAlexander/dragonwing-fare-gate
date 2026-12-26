import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from app.counter import LaneCounter
from app.replay import App, replay

LINE = ((100, 200), (200, 200)); OUT = (150, 100)


def head(y, x=150, w=40, p=0.9): return (p, x - w / 2, y - 25, x + w / 2, y + 25)


def walk(*starts, frames=60, step=10, x=150): return [[head(y - step * f, x) for y in starts if 0 < y - step * f < 400] for f in range(frames)]


def count(frames):
    c = LaneCounter(LINE, OUT)
    for f, h in enumerate(frames): c.update(f, h)
    return c.count, c.back


def test_one(): assert count(walk(380)) == (1, 0)
def test_two_close_heads(): assert count(walk(380, 425)) == (2, 0)
def test_beside_the_lane(): assert count(walk(380, x=300)) == (0, 0)
def test_wrong_way(): assert count([h for h in reversed(walk(380, frames=38))]) == (0, 1)


def test_wobble_on_the_line_counts_once():
    ys = [260, 250, 240, 230, 220, 205, 196, 203, 195, 204, 190, 180, 170, 160]; assert count([[head(y)] for y in ys]) == (1, 0)


def test_short_gap_in_sight():
    f = walk(380); f[17] = f[18] = f[19] = []; assert count(f) == (1, 0)


def hide(frames, a, b): return [[] if a <= f <= b else h for f, h in enumerate(frames)]


def test_hidden_right_before_the_line_still_counts(): assert count(hide(walk(380), 16, 60)) == (1, 0)
def test_hidden_across_the_line_and_seen_again_counts_once(): assert count(hide(walk(380), 15, 21)) == (1, 0)
def test_hidden_too_far_before_the_line_does_not_count(): assert count(hide(walk(380), 5, 60)) == (0, 0)


def test_standing_still_and_then_hidden_does_not_count():
    f = walk(380)[:15] + [[head(240)]] * 12; assert count(f + [[]] * 20) == (0, 0)


def test_two_wrong_detections_never_coast_over(): assert count([[head(230)], [head(218)]] + [[]] * 20) == (0, 0)


def test_first_seen_on_the_line_counts(): assert count([[]] * 3 + walk(205)) == (1, 0)
def test_first_seen_past_the_line_does_not_count(): assert count(walk(170)) == (0, 0)
def test_first_seen_just_before_the_line_counts(): assert count(walk(222)) == (1, 0)
def test_standing_on_the_line_does_not_count(): assert count([[head(200 + (f % 3) * 4)] for f in range(40)]) == (0, 0)
def test_a_box_of_three_frames_does_not_count(): assert count([[head(y)] for y in (225, 205, 180)] + [[]] * 20) == (0, 0)


def test_replay_one_ticket_two_people():
    app = App([{"name": "1", "line": LINE, "out": OUT}])
    ev = replay(app, enumerate(walk(380, 425)), [{"t": 0.5, "lane": "1"}], 12)
    assert [e["text"] for e in ev] == ["1 ticket, 2 people"] * 2 and ev[0]["event"] == "mismatch"
