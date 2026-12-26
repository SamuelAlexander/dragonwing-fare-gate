"""On the board: the published app, unchanged, with the model's raw head scores saved beside it: scores.py OUT.npy <gate_app.py arguments>
OUT.npy: frames x 8400, "something is here" x "it is a head", for the grids of 80, 40 and 20 cells a side (app/heads.py)."""
import atexit, pathlib, runpy, sys
import numpy as np
R = pathlib.Path(__file__).resolve().parents[2]; sys.path.insert(0, str(R)); import app.heads as H
out, S, plain = sys.argv[1], [], H.boxes
def boxes(o, *a): S.append((o[:, 4] * o[:, 6]).astype(np.float16)); return plain(o, *a)
H.boxes = boxes; sys.argv = [str(R / "scripts/gate_app.py"), *sys.argv[2:]]
try: runpy.run_path(sys.argv[0], run_name="__main__")
finally: np.save(out, np.array(S))
