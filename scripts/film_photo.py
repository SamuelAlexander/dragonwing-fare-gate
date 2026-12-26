"""Photos for the brand covers (brand/tools/render.py): the pair in the middle gate, from the video's scene, with the app's own head boxes.

FARE_SCENE: the render folder (frames/), default /Volumes/StudioWork/fare-gate/renders/film. The boxes are the app's run on it (scripts/film_run.sh).
"""
import json, os, pathlib, sys
from PIL import Image
sys.path.insert(0, os.path.expanduser("~/Projects/studio/brand"))
import fine as F
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from tiny import tiny
SCENE = pathlib.Path(os.environ.get("FARE_SCENE", "/Volumes/StudioWork/fare-gate/renders/film")); APP = pathlib.Path("~/Datasets/fare-gate/synth/app/film").expanduser(); T = 3.75      # seconds into the scene


def pair(w, h):
    im = Image.open(sorted((SCENE / "frames").iterdir())[round(T * 24)]).convert("RGB"); top = (im.height - im.width) // 2; im = im.crop((0, top, im.width, top + im.width)); k = im.width / 640; heads = [json.loads(l) for l in open(APP / "heads.jsonl")][round(T * 12)]["d"]
    # the app sees the middle square of a tall render, and its boxes count from there
    ch = 250; cw = ch * w / h                                    # the crop in detection pixels: the pair fills its height
    if cw > 600: cw = 600; ch = cw * h / w
    x0, y0 = 320 - cw / 2, 345 - ch / 2; z = w / cw; im = im.resize((w, h), Image.LANCZOS, box=(x0 * k, y0 * k, (x0 + cw) * k, (y0 + ch) * k)); o = F.Overlay(im, s=max(w, h) / 1200)
    for _, p, x1, y1, x2, y2 in (b for b in heads if b[0] == "head" and b[1] >= .35 and abs((b[2] + b[4]) / 2 - 320) < 60): o.box(((x1 - x0) * z, (y1 - y0) * z, (x2 - x1) * z, (y2 - y1) * z))
    return tiny(o.render().convert("RGB"), size=max(round(min(w, h) * .015), 11))      # every rendered picture says so, after a crop too
