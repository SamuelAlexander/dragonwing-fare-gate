#!/usr/bin/env python3
"""What the app knew in every frame of the board's live run: heads, tracks, counts, crossings.

    uv run --with numpy scripts/explainer/trace.py RUN_DIR DIR OUT.json        (RUN_DIR: results/paint/take1, DIR: what prepare.py wrote)

The board logs heads and events. This replays its heads through the same app code to get the tracks and the counts in between, and stops if the replay's events differ from the board's.
Coordinates are in the 640 x 640 picture the app sees. A tap counts from the first frame after it, as on the board.
"""
import json, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from app.replay import App, read
run, d = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2]); FPS = 12
board = [json.loads(l) for l in open(run / "live/events.jsonl")]; taps = [json.loads(l) for l in open(d / "taps.jsonl")]; app = App(json.loads((d / "lanes.json").read_text())["lanes"])
# the live run stamps a tap with the frame in which it arrived: read those times back from the board's own passes, else use the tap's own frame
F, ev, cross, todo = [], [], [], list(taps)
import math
for r in todo: r["seen"] = math.ceil(r["t"] * FPS - 1e-6) / FPS
starts = {}
for e in board:
    if e["event"] == "pass": starts.setdefault(e["lane"], []).append(e["start"])
for lane, s in starts.items():
    first = [r for r in todo if r["lane"] == lane]; i = 0
    for e in [e for e in board if e["event"] == "pass" and e["lane"] == lane]: first[i]["seen"] = max(first[i]["seen"], e["start"]); i += e["tickets"]
for f, heads in read(run / "live/heads.jsonl"):
    t = f / FPS; new = []
    for r in [r for r in todo if r["seen"] <= t + 1e-3 and "done" not in r]: r["done"] = 1; new += app.tap(r["lane"], t)
    for name, c in app.count.items():
        for track, way, _ in c.update(f, heads): cross.append(dict(t=round(t, 3), lane=name, track=track, way=way, late=round(c.ago.get(track, 0) / FPS, 3))); new += app.gates.cross(name, t, way, track, at=t - c.ago.get(track, 0) / FPS)
    new += app.gates.tick(t); ev += new
    F.append(dict(f=f, t=round(t, 4), heads=[h for h in heads if h[0] >= .35], events=new, lanes={k: dict(tickets=p.tickets, people=p.people, alert=p.said > 0) if p else None for k, p in app.gates.now.items()},
                  tracks={k: [dict(id=q.id, path=list(q.path), seen=q.miss == 0, hits=q.hits, x=round(q.x, 1), y=round(q.y, 1)) for q in c.tracks] for k, c in app.count.items()}))
key = lambda E: [(e["event"], e["lane"], e["tickets"], e["people"], round(e["t"] * FPS)) for e in E]
if key(ev) != key(board): sys.exit(f"the replay differs from the board:\n{key(ev)}\n{key(board)}")
pathlib.Path(sys.argv[3]).write_text(json.dumps(dict(fps=FPS, taps=taps, crossings=cross, events=board, frames=F)))
print("same events as the board:", key(board)); [print(c) for c in cross]; print([(r["lane"], r["t"], round(r["seen"], 3)) for r in taps])
for g in F[::6]: print(g["t"], [(q["id"], q["seen"]) for q in g["tracks"]["lane2"]], g["lanes"], [h[0] for h in g["heads"]])
