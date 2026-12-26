"""People cut out of the picture, so the lane's paint stays behind them. Only for the drawings: the app never uses it.

The masks come from a YOLO26 segmentation file (640 x 640 input: boxes, scores, 32 numbers each, 160 x 160 prototypes). Name it in the environment as SEG_MODEL.
"""
import os
import cv2, numpy as np
CUT = (0, 24, 26, 28)                                                         # COCO classes: person, backpack, handbag, suitcase
EDGE = 0.75                                                                   # above 0: a little inside the model's own edge, which is too wide


def cut(boxes, scores, coeffs, kinds, protos, region, size, low=0.35):
    """The model's five results -> 0 to 1 per pixel of the picture, people and their bags = 1. region: x, y, width, height of the picture inside the input; size: width, height of the picture."""
    (w, h), (rx, ry, rw, rh) = size, region; out = np.zeros((h, w), np.float32); j = np.flatnonzero(np.isin(kinds.reshape(-1), CUT) & (scores.reshape(-1) >= low))
    if not len(j): return out
    b, s = boxes.reshape(-1, 4)[j], scores.reshape(-1)[j]; keep = np.array(cv2.dnn.NMSBoxes(np.c_[b[:, :2], b[:, 2:] - b[:, :2]].tolist(), s.tolist(), low, 0.6)).reshape(-1).astype(int)
    p = protos.reshape(160, 160, -1)[round(ry / 4):round((ry + rh) / 4), round(rx / 4):round((rx + rw) / 4)]; ph, pw = p.shape[:2]
    for q in keep:
        x1, y1, x2, y2 = (b[q] - np.array([rx, ry, rx, ry])) / np.array([rw, rh, rw, rh]); a, c = max(int(y1 * ph) - 2, 0), min(int(y2 * ph) + 3, ph); d, e = max(int(x1 * pw) - 2, 0), min(int(x2 * pw) + 3, pw)
        if c <= a or e <= d: continue
        m = p[a:c, d:e] @ coeffs.reshape(-1, p.shape[2])[j[q]]; top, bot, left, right = round(a * h / ph), round(c * h / ph), round(d * w / pw), round(e * w / pw)
        m = cv2.resize(m.astype(np.float32), (right - left, bot - top), interpolation=cv2.INTER_CUBIC); part = out[top:bot, left:right]; np.maximum(part, np.clip((m - EDGE) * 1.5 + 0.5, 0, 1), out=part)
    return out


class Seg:
    def __init__(self, threads=2):
        from ai_edge_litert.interpreter import Interpreter
        self.it = Interpreter(model_path=os.path.expanduser(os.environ["SEG_MODEL"]), num_threads=threads); self.it.allocate_tensors()
        self.i, self.o = self.it.get_input_details()[0], {d["name"]: d["index"] for d in self.it.get_output_details()}

    def __call__(self, bgr):
        h, w = bgr.shape[:2]; k = 640 / max(h, w); c = np.zeros((640, 640, 3), np.uint8); im = cv2.resize(bgr, (round(w * k), round(h * k)), interpolation=cv2.INTER_AREA); c[:im.shape[0], :im.shape[1]] = im
        self.it.set_tensor(self.i["index"], np.float32(c[None, ..., ::-1]) / 255); self.it.invoke()
        return cut(*(self.it.get_tensor(self.o[x])[0] for x in ("boxes", "scores", "mask_coeffs", "class_idx", "mask_protos")), (0, 0, im.shape[1], im.shape[0]), (w, h))
