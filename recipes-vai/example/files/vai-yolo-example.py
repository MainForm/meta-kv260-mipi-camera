#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Run the KV260 B3136 YOLOv4-tiny 480 model on one photo."""
import argparse
import os
import time

import cv2
import numpy as np
import vart
import xir

# BitBake substitutes the installed path. In a checkout use the adjacent files.
DATA_DIR = "@DATADIR@"
if DATA_DIR.startswith("@"):
    DATA_DIR = os.path.dirname(os.path.abspath(__file__))

# Anchor masks from Darknet yolov4-tiny.cfg, indexed by output stride.
ANCHORS = {32: np.array([[81, 82], [135, 169], [344, 319]]),
           16: np.array([[23, 27], [37, 58], [81, 82]])}
CLASSES = (
    "person|bicycle|car|motorcycle|airplane|bus|train|truck|boat|traffic light|"
    "fire hydrant|stop sign|parking meter|bench|bird|cat|dog|horse|sheep|cow|"
    "elephant|bear|zebra|giraffe|backpack|umbrella|handbag|tie|suitcase|frisbee|"
    "skis|snowboard|sports ball|kite|baseball bat|baseball glove|skateboard|"
    "surfboard|tennis racket|bottle|wine glass|cup|fork|knife|spoon|bowl|banana|"
    "apple|sandwich|orange|broccoli|carrot|hot dog|pizza|donut|cake|chair|couch|"
    "potted plant|bed|dining table|toilet|tv|laptop|mouse|remote|keyboard|cell phone|"
    "microwave|oven|toaster|sink|refrigerator|book|clock|vase|scissors|teddy bear|"
    "hair drier|toothbrush"
).split("|")


def preprocess(image, point, size):
    """Letterbox to the model input size, convert BGR to RGB and quantize to NHWC INT8."""
    h, w = image.shape[:2]
    ratio = size / max(w, h)
    rw, rh = max(1, round(w * ratio)), max(1, round(h * ratio))
    x, y = (size - rw) // 2, (size - rh) // 2
    canvas = np.full((size, size, 3), 114, np.uint8)
    canvas[y:y+rh, x:x+rw] = cv2.resize(image, (rw, rh))
    lut = np.floor(np.arange(256) * (2.0 ** point / 255) + 0.5).clip(0, 127)
    rgb = cv2.cvtColor(canvas, cv2.COLOR_BGR2RGB)
    return cv2.LUT(rgb, lut.astype(np.int8))[None], ratio, np.array([x, y])


def sigmoid(x):
    return 1 / (1 + np.exp(-np.clip(x, -80, 80)))


def decode(buffer, point, threshold, size):
    """Decode one head into center coordinates, dimensions and COCO scores."""
    n = buffer.shape[1]
    rows = buffer.reshape(n, n, 3, 85)
    scale = 2.0 ** -point
    obj = sigmoid(rows[..., 4].astype(np.float32) * scale)
    y, x, a = np.where(obj >= threshold)
    logits = rows[y, x, a].astype(np.float32) * scale
    center = (np.stack((x, y), 1) + 1.05 * sigmoid(logits[:, :2]) - 0.025) * (size / n)
    wh = np.exp(np.clip(logits[:, 2:4], -16, 16)) * ANCHORS[size // n][a]
    scores = obj[y, x, a, None] * sigmoid(logits[:, 5:])
    return np.concatenate((center, wh, scores), axis=1)


def detect(image, model, threshold):
    graph = xir.Graph.deserialize(model)
    parts = graph.get_root_subgraph().toposort_child_subgraph()
    dpus = [p for p in parts if p.has_attr("device") and p.get_attr("device") == "DPU"]
    if len(dpus) != 1 or dpus[0].get_attr("dpu_fingerprint") != 0x0101000056010406:
        raise ValueError("Expected a single KV260 B3136 DPU subgraph")
    runner = vart.Runner.create_runner(dpus[0], "run")
    source, = runner.get_input_tensors()
    outputs = runner.get_output_tensors()
    size = source.dims[1]
    expected = [(1, size // stride, size // stride, 255) for stride in (32, 16)]
    if (size not in (416, 480, 544) or list(source.dims) != [1, size, size, 3]
            or sorted(tuple(t.dims) for t in outputs) != expected):
        raise ValueError("Expected YOLOv4-tiny COCO INT8 tensors at 416, 480 or 544")

    data, ratio, pad = preprocess(image, source.get_attr("fix_point"), size)
    print(f"Input image: {image.shape[1]}x{image.shape[0]} px")
    print(f"Model input: {data.shape[2]}x{data.shape[1]} px (RGB INT8)")
    buffers = [np.empty(t.dims, np.int8) for t in outputs]
    start = time.perf_counter()
    job = runner.execute_async([data], buffers)
    if job[1] or runner.wait(job):
        raise RuntimeError("VART DPU execution failed")
    print(f"Inference time (VART execute + wait): {(time.perf_counter() - start)*1000:.2f} ms")

    pred = np.concatenate([decode(b, t.get_attr("fix_point"), threshold, size)
                           for b, t in zip(buffers, outputs)])
    pred = pred[pred[:, 4:].max(axis=1) >= threshold]
    if not len(pred):
        return []
    ids = pred[:, 4:].argmax(axis=1)
    scores = pred[:, 4:].max(axis=1)
    # Undo padding, clip to the photo and suppress overlaps within each class.
    center, half = pred[:, :2] - pad, pred[:, 2:4] / 2
    bounds = image.shape[1::-1]
    lo = np.clip((center - half) / ratio, 0, bounds)
    hi = np.clip((center + half) / ratio, 0, bounds)
    boxes = np.hstack((lo, hi - lo)).round().astype(np.int32)
    keep = cv2.dnn.NMSBoxesBatched(boxes.tolist(), scores.tolist(), ids.tolist(),
                                   threshold, 0.45)
    return [(CLASSES[ids[i]], scores[i], boxes[i].tolist())
            for i in np.asarray(keep, dtype=int).ravel() if min(boxes[i, 2:]) > 0]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("inputs", nargs="*", metavar="FILE",
                        help="optional [model.xmodel] image.jpg (defaults: tiny4.xmodel, dog_cat.jpg)")
    parser.add_argument("--model", default=None, help="override the bundled B3136 model")
    parser.add_argument("--confidence", type=float, default=0.35)
    parser.add_argument("-o", "--output", help="optional annotated image")
    args = parser.parse_args()
    if len(args.inputs) > 2 or (len(args.inputs) == 2 and args.model):
        parser.error("use [model.xmodel] image.jpg or --model model.xmodel [image.jpg]")
    model = args.model or os.path.join(DATA_DIR, "tiny4.xmodel")
    photo = os.path.join(DATA_DIR, "dog_cat.jpg")
    if len(args.inputs) == 2:
        model, photo = args.inputs
    elif args.inputs:
        photo = args.inputs[0]
    if not 0 < args.confidence < 1:
        parser.error("confidence must be between 0 and 1")
    if args.output and os.path.realpath(args.output) in (os.path.realpath(photo), os.path.realpath(model)):
        parser.error("output must differ from input files")
    image = cv2.imread(photo)
    if image is None:
        parser.error(f"Cannot read image {photo}")
    try:
        with open(model, "rb"):
            pass
        with open("/dev/dpu", "r+b", buffering=0):
            pass
        hits = detect(image, model, args.confidence)
    except (OSError, ValueError, RuntimeError) as exc:
        parser.exit(1, f"{exc}\n")
    print(f"Detections: {len(hits)}")
    for name, score, (x, y, w, h) in hits:
        label = f"{name} {score:.2f}"
        print(f"{label}  x={x} y={y} w={w} h={h}")
        if args.output:
            cv2.rectangle(image, (x, y), (x+w, y+h), (0, 255, 0), 2)
            cv2.putText(image, label, (x, max(18, y-5)), cv2.FONT_HERSHEY_SIMPLEX,
                        0.6, (0, 255, 0), 2)
    if args.output and not cv2.imwrite(args.output, image):
        parser.exit(1, f"Cannot write {args.output}\n")


if __name__ == "__main__":
    main()
