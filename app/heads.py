"""The head model's raw output table -> head and body boxes in input pixels. NumPy and OpenCV only.

The model is YOLOX-S with three classes (body, head, hand). We read body and head. Each of three grids (strides 8, 16, 32) gives per cell
four box numbers, one "something is here" score and three class scores. Same math as scripts/detect.py, which made every saved result.
"""
import cv2, numpy as np
SIZE, STRIDES, NAMES = 640, (8, 16, 32), {0: "body", 1: "head"}
CELLS = [(SIZE // s) ** 2 for s in STRIDES]
GRID = np.concatenate([np.stack(np.meshgrid(np.arange(SIZE // s), np.arange(SIZE // s)), -1).reshape(-1, 2) for s in STRIDES])
STRIDE = np.concatenate([np.full((n, 1), s) for n, s in zip(CELLS, STRIDES)])


def table(tensors):
    """tensors: six arrays (1, 4, H, W), for each grid the box map and then the score map (scripts/merge_outputs.py) -> 8400 x 8."""
    t = {}
    for a in tensors: t.setdefault(a.shape[2], []).append(a[0].reshape(4, -1).T)
    for box, score in t.values():
        if score.min() < 0 or score.max() > 1: raise ValueError("score map expected after each box map")
    return np.concatenate([np.concatenate(t[SIZE // s], 1) for s in STRIDES])


def boxes(o, floor=0.10):
    """8400 x 8 table -> [[class, score, x1, y1, x2, y2]]."""
    xy, wh = (o[:, :2] + GRID) * STRIDE, np.exp(o[:, 2:4]) * STRIDE; out = []
    for c, name in NAMES.items():
        s = o[:, 4] * o[:, 5 + c]; k = s > floor; b = np.concatenate([xy[k] - wh[k] / 2, xy[k] + wh[k] / 2], 1); s = s[k]
        if len(b) == 0: continue
        keep = cv2.dnn.NMSBoxes(np.concatenate([b[:, :2], b[:, 2:] - b[:, :2]], 1).astype(float).tolist(), s.astype(float).tolist(), floor, 0.65 if name == "body" else 0.5)
        out += [[name, float(s[i]), *map(float, b[i])] for i in np.array(keep).flatten()]
    return out
