#!/usr/bin/env python3
"""The fare gate app on the IQ-9075, in the QIM SDK 2.1 container.

    file -> v4l2h264dec -> qtimlvconverter -> qtimltflite (NPU, 8-bit head model) -> appsink -> Python: boxes, lane counters, tickets, zone -> events

    python3 scripts/gate_app.py --input clips/mix-40.mp4 --lanes runs/mix-40.lanes.json --taps runs/mix-40.taps.jsonl --out runs/mix-40
--taps feeds saved taps at their own time in the video. --mqtt HOST takes them live from faregate/tap instead and plays the clip at its real speed.
Writes OUT/heads.jsonl (same form as scripts/detect.py), OUT/events.jsonl and OUT/counts.json.
"""
import argparse, json, os, pathlib, re, sys, time, traceback
import numpy as np
import gi
gi.require_version("Gst", "1.0")
from gi.repository import Gst, GLib
ROOT = pathlib.Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT))
from app.heads import boxes, table
from app.replay import App
from app.zone import Zone
QNN = "delegate=external external-delegate-path=libQnnTFLiteDelegate.so external-delegate-options=QNNExternalDelegate,backend_type=htp;"
ap = argparse.ArgumentParser(); ap.add_argument("--input", required=True); ap.add_argument("--lanes", required=True); ap.add_argument("--taps"); ap.add_argument("--mqtt")
ap.add_argument("--out", required=True); ap.add_argument("--model", default=str(ROOT / "models/heads_w8a8_6out.tflite")); a = ap.parse_args()
cfg = json.load(open(a.lanes)); app = App(cfg["lanes"]); zones = [Zone(z["name"], z["poly"]) for z in cfg.get("zones", [])]
todo = sorted((json.loads(l) for l in open(a.taps)), key=lambda r: r["t"]) if a.taps else []
out = pathlib.Path(a.out); out.mkdir(parents=True, exist_ok=True); H, E = open(out / "heads.jsonl", "w"), open(out / "events.jsonl", "w")
bus = None
if a.mqtt: from app.bus import Bus; bus = Bus(a.mqtt)
S = {"f": 0, "t": 0.0, "py": 0.0, "err": 0, "shapes": None}


def say(events):
    for e in events:
        E.write(json.dumps(e) + "\n"); E.flush(); print(f"{e['t']:7.2f} s  {e['event']}: {e['text']}" + (f" ({e['lane']})" if "lane" in e else ""), flush=True)
        if bus: bus.event(e)


def feed(t):
    while todo and todo[0]["t"] <= t: r = todo.pop(0); say(app.tap(r["lane"], r["t"]))
    if bus:
        for lane in bus.taps():
            if lane in app.count: say(app.tap(lane, t))


def on_frame(sink):
    try:
        s = sink.emit("pull-sample"); buf = s.get_buffer(); t0 = time.perf_counter()
        if S["shapes"] is None:                                    # the caps list the output shapes, in the buffer's order
            d = s.get_caps().to_string(); print("caps:", d, flush=True); d = d.split("dimensions=")[1]
            S["shapes"] = [tuple(int(v) for v in re.findall(r"\d+", re.sub(r"\([a-z]+\)", "", g))) for g in re.findall(r"<([^<>]+)>", d)]
        ok, m = buf.map(Gst.MapFlags.READ); v = np.frombuffer(bytes(m.data), np.float32); buf.unmap(m); T, i = [], 0
        for sh in S["shapes"]: n = int(np.prod(sh)); T.append(v[i:i + n].reshape(sh)); i += n
        d = boxes(table(T)); t = s.get_segment().to_running_time(Gst.Format.TIME, buf.pts) / 1e9; f = S["f"]        # not the raw pts: an H.264 clip with B-frames starts at 2 frames, not 0
        heads = [tuple(b[1:]) for b in d if b[0] == "head"]
        H.write(json.dumps({"f": f, "d": [[n, round(p, 3), *(round(c, 1) for c in b)] for n, p, *b in d]}) + "\n")
        feed(t); say(app.frame(f, t, heads))
        for z in zones: say(z.update(t, heads))
        S["f"] += 1; S["t"] = t; S["py"] += time.perf_counter() - t0
    except Exception:
        S["err"] += 1; traceback.print_exc()
    return Gst.FlowReturn.OK


Gst.init(None)
pipe = Gst.parse_launch(f"filesrc location={os.path.abspath(a.input)} ! qtdemux ! queue ! h264parse ! v4l2h264dec capture-io-mode=dmabuf output-io-mode=dmabuf ! video/x-raw,format=NV12 ! queue"
                        f" ! qtimlvconverter mode=image-batch-non-cumulative image-disposition=stretch subpixel-layout=reverse ! queue ! qtimltflite model={a.model} {QNN} ! queue"
                        f" ! appsink name=out emit-signals=true sync={'true' if a.mqtt else 'false'} async=false max-buffers=0")
pipe.get_by_name("out").connect("new-sample", on_frame); loop = GLib.MainLoop(); b = pipe.get_bus(); b.add_signal_watch(); bad = []
def on_msg(_, m):
    if m.type == Gst.MessageType.ERROR: bad.append(str(m.parse_error()))
    if m.type in (Gst.MessageType.ERROR, Gst.MessageType.EOS): loop.quit()
b.connect("message", on_msg); t0 = time.perf_counter(); pipe.set_state(Gst.State.PLAYING); loop.run(); wall = time.perf_counter() - t0; pipe.set_state(Gst.State.NULL)
for k in range(1, 121): feed(S["t"] + k / 10); say(app.gates.tick(S["t"] + k / 10))         # let the last passes end
H.close(); E.close(); (out / "counts.json").write_text(json.dumps(app.gates.table(), indent=1))        # by hand: the exit does not always flush
if bus: bus.counts(app.gates.table()); time.sleep(.5); bus.close()
print(f"{a.input}: {S['f']} frames in {wall:.2f} s, first-frame setup included; Python {1000 * S['py'] / max(S['f'], 1):.1f} ms a frame; errors {S['err'] + len(bad)}")
if bad or S["err"] or not S["f"]: sys.exit("FAILED " + " ".join(bad))
