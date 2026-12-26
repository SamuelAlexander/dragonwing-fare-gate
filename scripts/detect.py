#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# dependencies = ["onnxruntime", "ai-edge-litert", "numpy", "opencv-python-headless"]
# ///
"""Run one model over clips and keep every raw detection, so counting rules can be tuned without re-running it.

    uv run scripts/detect.py --model heads|person|pose|wb-s|wb-c --out DIR CLIP.mp4 [CLIP ...] [--cap none|gray|dark]

heads   YOLOX-S body/head/hand (PINTO model zoo 426, Apache-2.0), float ONNX: classes body and head
person  RTMDet-m person detector (Qualcomm AI Hub, w8a8), the control
pose    RTMO-s (Apache-2.0), float ONNX: a person's head point is the middle of the shoulders and face points
wb-*    YOLOv9 whole-body detector (PINTO model zoo 471, MIT), float ONNX, sizes t, s, c. Its 34 outputs include guesses of sex, which we
        drop here: only body, child, wheelchair and head are read. --coreml runs it on the Mac's own accelerator.
Without --npu this is a CPU reference, not a board result. Writes DIR/CLIP.MODEL.jsonl: one line a frame,
{"f": frame, "d": [[class, score, x1, y1, x2, y2], ...]} in clip pixels.
--cap repaints bright yellow-green pixels (the Juelich caps) gray or near black, to test what the caps do.
"""
import argparse, json, pathlib, time
import cv2, numpy as np

HOME = pathlib.Path.home()
NPU = "/usr/lib/libQnnTFLiteDelegate.so"
MODELS = pathlib.Path(__file__).resolve().parents[1] / "models"
WB = HOME / "Datasets/fare-gate/models/wholebody34"
W = {**{f"wb-{m}": WB / f"yolov9_{m}_wholebody34_0100_1x3x640x640.onnx" for m in "tsc"},
     "heads": MODELS / "heads.onnx",
     "pose": next((p for p in (MODELS / "pose.onnx", HOME / "Datasets/fare-gate/models/rtmo_s/model.onnx") if p.exists()), None),
     "person": HOME / "Projects/dragonwing-fall-detection/models/hrnet_pose_w8a8/person_detector.tflite"}
FLOOR = 0.10


def nms(b, s, thr):
    return [] if len(b) == 0 else list(np.array(cv2.dnn.NMSBoxes(
        [[float(x1), float(y1), float(x2 - x1), float(y2 - y1)] for x1, y1, x2, y2 in b], s.astype(float).tolist(), FLOOR, thr)).flatten())


def npu(path):
    """A TFLite interpreter on NPU core 0 of the IQ-9075, default performance mode."""
    from ai_edge_litert.interpreter import Interpreter, load_delegate
    it = Interpreter(model_path=str(path), experimental_delegates=[load_delegate(NPU, options={"backend_type": "htp"})])
    it.allocate_tensors()
    return it


class Heads:
    names = {0: "body", 1: "head"}

    def __init__(self, threads):
        if a.npu:
            it = npu(MODELS / "heads_w8a8.tflite"); i = it.get_input_details()[0]
            outs = sorted(it.get_output_details(), key=lambda d: int(d["name"].split("_")[-1]))

            def run(bgr):                                   # nine int8 maps -> the float model's 8400 x 8 table
                it.set_tensor(i["index"], (bgr[None].astype(np.int16) - 128).astype(np.int8)); it.invoke(); v = []
                for d in outs:
                    q, z = d["quantization"]; t = it.get_tensor(d["index"])[0]
                    v.append(((t.astype(np.float32) - z) * q).reshape(t.shape[0], -1).T)
                return np.concatenate([np.concatenate(v[k:k + 3], 1) for k in (0, 3, 6)])[None]
            self.run = run
        else:
            import onnxruntime as ort
            so = ort.SessionOptions(); so.intra_op_num_threads = threads
            so.log_severity_level = 3; s = ort.InferenceSession(str(W["heads"]), so, providers=["CoreMLExecutionProvider"] * getattr(a, "coreml", False) + ["CPUExecutionProvider"])
            self.run = lambda bgr: s.run(None, {"input": bgr.transpose(2, 0, 1)[None].astype(np.float32)})[0]
        g = [np.stack(np.meshgrid(np.arange(640 // s), np.arange(640 // s)), -1).reshape(-1, 2) for s in (8, 16, 32)]
        self.grid = np.concatenate(g); self.stride = np.concatenate([np.full((len(x), 1), s) for x, s in zip(g, (8, 16, 32))])

    def __call__(self, bgr):
        o = self.run(bgr)[0]
        xy = (o[:, :2] + self.grid) * self.stride; wh = np.exp(o[:, 2:4]) * self.stride
        out = []
        for c, name in self.names.items():
            s = o[:, 4] * o[:, 5 + c]; k = s > FLOOR
            b = np.concatenate([xy[k] - wh[k] / 2, xy[k] + wh[k] / 2], 1)
            out += [[name, float(s[k][i]), *map(float, b[i])] for i in nms(b, s[k], 0.65 if name == "body" else 0.5)]
        return out


class Whole:
    names = {0: "body", 2: "child", 5: "wheelchair", 7: "head"}

    def __init__(self, threads):
        import onnxruntime as ort
        o = ort.SessionOptions(); o.intra_op_num_threads = threads; o.log_severity_level = 3
        self.s = ort.InferenceSession(str(W[a.model]), o, providers=["CoreMLExecutionProvider"] * a.coreml + ["CPUExecutionProvider"])

    def __call__(self, bgr):
        o = self.s.run(None, {"images": bgr[..., ::-1].transpose(2, 0, 1)[None].astype(np.float32) / 255})[0][0]; out = []
        for c, name in self.names.items():
            k = o[4 + c] > FLOOR; x, y, w, h = o[:4, k]; b = np.stack([x - w / 2, y - h / 2, x + w / 2, y + h / 2], 1); s = o[4 + c, k]
            out += [[name, float(s[i]), *map(float, b[i])] for i in nms(b, s, 0.5 if name == "head" else 0.65)]
        return out


class Pose:
    def __init__(self, threads):
        import onnxruntime as ort
        o = ort.SessionOptions(); o.intra_op_num_threads = threads
        self.s = ort.InferenceSession(str(W["pose"]), o, providers=["CPUExecutionProvider"])
        self.inp = self.s.get_inputs()[0].name

    def __call__(self, bgr):
        d, k = self.s.run(None, {self.inp: bgr[..., ::-1].transpose(2, 0, 1)[None].astype(np.float32)})
        out = []
        for b, kp in zip(d[0], k[0]):
            if b[4] < FLOOR: continue
            use = kp[:7][kp[:7, 2] > 0.3]                   # nose, eyes, ears, shoulders
            if len(use) == 0: continue
            x, y = use[:, :2].mean(0); r = 20
            out += [["body", float(b[4]), *map(float, b[:4])], ["head", float(b[4]), float(x - r), float(y - r), float(x + r), float(y + r)]]
        return out


class Person:
    def __init__(self, threads):
        if a.npu:
            self.it = npu(MODELS / "person_w8a8.tflite")
        else:
            from ai_edge_litert.interpreter import Interpreter
            self.it = Interpreter(model_path=str(W["person"]), num_threads=threads); self.it.allocate_tensors()
        self.i = self.it.get_input_details()[0]; self.o = {d["name"]: d for d in self.it.get_output_details()}

    def get(self, n):
        d = self.o[n]; v = self.it.get_tensor(d["index"])[0]; s, z = d["quantization"]
        return (v.astype(np.float32) - z) * s if s else v

    def __call__(self, bgr):
        self.it.set_tensor(self.i["index"], bgr[..., ::-1][None].astype(self.i["dtype"])); self.it.invoke()
        b, s = self.get("boxes"), self.get("scores"); k = (s > FLOOR) & (self.get("class_idx") == 0)
        b, s = b[k], s[k]
        return [["body", float(s[i]), *map(float, b[i])] for i in nms(b, s, 0.65)]


def recolor(f, how):
    if how == "none": return f
    h = cv2.cvtColor(f, cv2.COLOR_BGR2HSV); m = cv2.inRange(h, (25, 60, 110), (50, 255, 255))
    m = cv2.dilate(m, np.ones((3, 3), np.uint8)) > 0
    f = f.copy(); g = f[m].mean(1, keepdims=True)
    f[m] = (g * (0.25 if how == "dark" else 0.8)).astype(np.uint8)
    return f


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--model", required=True, choices=list(W)); ap.add_argument("--out", required=True)
    ap.add_argument("--cap", default="none", choices=["none", "gray", "dark"]); ap.add_argument("--threads", type=int, default=2)
    ap.add_argument("--npu", action="store_true", help="on the board: 8-bit models on the NPU (models/)")
    ap.add_argument("--coreml", action="store_true", help="on the Mac: heads and wb models on Core ML")
    ap.add_argument("--tag", default="", help="added to the output name, e.g. npu")
    ap.add_argument("clips", nargs="+"); a = ap.parse_args()
    m = {"heads": Heads, "pose": Pose, "person": Person}.get(a.model, Whole)(a.threads)
    out = pathlib.Path(a.out); out.mkdir(parents=True, exist_ok=True)
    for c in a.clips:
        cap = cv2.VideoCapture(c); f = 0; t = time.time(); tag = a.model + a.tag + ("" if a.cap == "none" else f"-{a.cap}")
        with open(out / f"{pathlib.Path(c).stem}.{tag}.jsonl", "w") as w:
            while True:
                ok, im = cap.read()
                if not ok: break
                h, wd = im.shape[:2]
                if (h, wd) != (640, 640): raise SystemExit("clips must be 640 x 640")
                w.write(json.dumps({"f": f, "d": [[n, round(s, 3), *(round(v, 1) for v in b)] for n, s, *b in m(recolor(im, a.cap))]}) + "\n"); f += 1
        print(f"{c}: {f} frames, {1000 * (time.time() - t) / max(f, 1):.0f} ms a frame", flush=True)
