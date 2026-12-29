"""Inspect five published screenshots offline. No web access or output image files.

Use: python3 remeasure.py <source_directory> > readings.json
The source bytes and the expected local names are specified in assets.json.
"""
import hashlib
import io
import itertools
import json
from pathlib import Path
import sys

import numpy as np
from PIL import Image

SOURCE = Path(__file__).with_name("assets.json")
FILES = json.loads(SOURCE.read_text(encoding="utf-8"))["images"]

# Upper-left origin, boxes [left, top, right, bottom), grouped by scene.
# JP uses the same framing in the tool page and the Flash page. Only the top
# margin differs. The third illustration has two 377 x 503 panels.
JP = {
    "画面右侧脸颊": [366, 622, 444, 656],
    "前额": [414, 442, 456, 482],
    "扶耳的手": [100, 526, 120, 562],
    "画面左侧白袖": [94, 792, 152, 858],
    "画面右侧肩部衣料": [430, 1006, 496, 1064],
    "画面右侧头发": [522, 332, 606, 384],
    "左上墙面": [26, 266, 128, 338],
    "右侧条纹间浅色垫面": [676, 628, 716, 688],
    "左侧浅色靠背": [28, 560, 64, 610],
    "眼周深色处": [396, 548, 436, 580],
}
# TH uses different scales in the two screenshots. Each region is recorded
# directly in the three original frames. No resampling or pixel alignment.
TH = {
    "面颊": [[285, 399, 322, 438], [813, 400, 849, 439], [293, 377, 327, 415]],
    "额头": [[230, 325, 268, 349], [758, 326, 796, 350], [240, 305, 276, 329]],
    "手背": [[313, 634, 349, 676], [840, 635, 876, 677], [319, 604, 353, 644]],
    "白格": [[62, 592, 77, 605], [590, 593, 605, 606], [77, 563, 92, 576]],
    "黄叶": [[414, 487, 437, 508], [941, 488, 964, 509], [416, 462, 438, 482]],
    "绿叶": [[100, 194, 164, 219], [628, 196, 692, 221], [114, 180, 176, 204]],
    "红果": [[137, 319, 158, 335], [665, 320, 686, 336], [150, 300, 170, 315]],
    "发丝": [[320, 466, 348, 522], [847, 467, 875, 523], [325, 442, 352, 496]],
    "颈部": [[211, 530, 269, 556], [739, 531, 797, 557], [221, 503, 277, 528]],
    "后排细叶": [[396, 348, 445, 390], [923, 349, 972, 391], [399, 328, 446, 368]],
}


def read(root, key):
    record = FILES[key]
    raw = (root / record["file"]).read_bytes()
    if hashlib.sha256(raw).hexdigest() != record["sha256"]:
        raise ValueError(f"{key} bytes differ from published snapshot")
    with Image.open(io.BytesIO(raw)) as image:
        if image.size != (record["width"], record["height"]) or image.mode != "RGB":
            raise ValueError(f"Unexpected dimensions or color mode for {key}")
        return np.asarray(image, dtype=np.float64)


def patch(image, box, jitter):
    x, y, r, b = box
    h, w = image.shape[:2]
    if not (jitter <= x < r <= w - jitter and jitter <= y < b <= h - jitter):
        raise ValueError(f"Out-of-bounds box {box}")
    offsets = range(-jitter, jitter + 1)
    values = []
    for dx, dy in itertools.product(offsets, repeat=2):
        raw = image[y + dy:b + dy, x + dx:r + dx]
        luma = raw @ np.array([0.2126, 0.7152, 0.0722])
        rb = raw[:, :, 0] - raw[:, :, 2]
        values.append([np.median(luma), np.median(rb)])
    return np.array(values)


def num(n):
    return round(float(n), 2)


def compare(a, b, left, right, jitter):
    va, vb = patch(a, left, jitter), patch(b, right, jitter)
    out = {"a": left, "b": right, "jitter": jitter}
    for k, name in enumerate(["Y", "R-B"]):
        x, y = va[:, k], vb[:, k]
        zero = len(x) // 2
        out[name] = {
            "from": num(x[zero]),
            "to": num(y[zero]),
            "diff": num(y[zero] - x[zero]),
            "range": [num(y.min() - x.max()), num(y.max() - x.min())],
        }
    return out


def measure(root):
    j1, j2, j3, t1, t2 = [read(root, k) for k in ("J1", "J2", "J3", "T1", "T2")]
    out = {k: {} for k in ("J1-J2", "J3-left-right", "T1-left-right", "T1-right-T2")}
    for label, box in JP.items():
        x, y, r, b = box
        offset = [x, y - 32, r, b - 32]
        out["J1-J2"][label] = compare(j1, j2, box, offset, 2)
        left = [x // 2, (y - 206) // 2, r // 2, (b - 206) // 2]
        right = [left[0] + 377, left[1], left[2] + 377, left[3]]
        out["J3-left-right"][label] = compare(j3, j3, left, right, 1)
    for label, (x, y, z) in TH.items():
        out["T1-left-right"][label] = compare(t1, t1, x, y, 2)
        out["T1-right-T2"][label] = compare(t1, t2, y, z, 2)
    return out


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("Expected one local source directory")
    print(json.dumps(measure(Path(sys.argv[1])), ensure_ascii=False, separators=(",", ":")))
