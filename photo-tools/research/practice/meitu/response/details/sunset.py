#!/usr/bin/env python3
"""Read-only check on two intervals in the shared sunset recording."""
import argparse
import json
from pathlib import Path
import subprocess as sp
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
REC = HERE.parent / "recordings"
sys.path.insert(0, str(REC))
from measure import verify_video  # Same local silent-video checks as the main study.

PLAN = json.loads((HERE / "sunset.json").read_text(encoding="utf-8"))
SOURCE = json.loads((REC / "panels.json").read_text(encoding="utf-8"))["sunset"]


def decode(path, ids):
    verify_video(path, SOURCE)
    w, h = SOURCE["size"]
    if PLAN["page"] != SOURCE["url"] or PLAN["fps"] != SOURCE["fps"]:
        raise ValueError("Source metadata differs from the main study")
    select = "+".join(f"eq(n\\,{i})" for i in ids)
    args = ["ffmpeg", "-nostdin", "-v", "error", "-threads", "2", "-filter_threads", "1",
            "-protocol_whitelist", "file,pipe", "-i", str(path), "-map", "0:v:0", "-an",
            "-vf", "select=" + select, "-fps_mode", "passthrough",
            "-pix_fmt", "rgb24", "-f", "rawvideo", "pipe:1"]
    frames = {}
    with sp.Popen(args, stdin=sp.DEVNULL, stdout=sp.PIPE) as proc:
        for i in ids:
            raw = proc.stdout.read(w * h * 3)
            if len(raw) != w * h * 3:
                raise ValueError(f"Missing frame {i}")
            rgb = np.frombuffer(raw, dtype=np.uint8).reshape(h, w, 3)
            # Keep the full-resolution study area, with 10 px to spare on each side.
            roi = rgb[238:494, 540:1080].copy()
            y = np.sum(roi * [.2126, .7152, .0722], axis=2).astype(np.float32).astype(float)
            frames[i] = roi, y
        if proc.stdout.read(1) or proc.wait() != 0:
            raise ValueError("Unexpected decoder output")
    return frames


def med(x):
    a = x.flatten()
    return round(float(np.partition(a, a.size // 2)[a.size // 2]), 3)


def grad(img, y, x):
    return np.concatenate((img[y + 3, x] - img[y - 3, x], img[y, x + 3] - img[y, x - 3]))


def texture(img, y, x, d):
    hx = np.abs(2 * img[y, x] - img[y, x - d] - img[y, x + d])
    hy = np.abs(2 * img[y, x] - img[y - d, x] - img[y + d, x])
    return round(float(np.mean((hx + hy) / 4)), 4)


def compare(start, end, box, step):
    x0, y0, w, h = box
    if x0 < 540 or y0 < 238 or x0 + w > 1080 or y0 + h > 494 or min(w, h) < 15:
        raise ValueError("Invalid study area")
    y, x = np.mgrid[y0 + 7:y0 + h - 7:step, x0 + 7:x0 + w - 7:step]
    y, x = y.ravel() - 238, x.ravel() - 540
    a, l0 = start
    b, l1 = end
    dy = l1[y, x] - l0[y, x]
    dr, dg, db = (b[y, x].astype(int) - a[y, x]).T
    row = {
        "n": len(y), "dY": med(dy), "dY_MAE": round(float(np.mean(np.abs(dy))), 3),
        "dBlue": med(db - .5 * (dr + dg)),
        "detail": [texture(im, y, x, d) for d in (1, 6) for im in (l0, l1)]
    }
    if step == 4:
        u = grad(l0, y, x)
        scores = []
        for dx in range(-2, 3):
            for dy in range(-2, 3):
                v = grad(l1, y + dy, x + dx)
                s = np.sum(u * v) / np.sqrt(np.sum(u * u) * np.sum(v * v))
                scores.append([round(float(s), 6), dx, dy])
        row["bestTwo"] = sorted(scores, reverse=True)[:2]
    return row


def run(path):
    ids = sorted({n for channel in ("blueHighlight", "clarity") for n, _ in PLAN[channel]})
    frames = decode(path, ids)
    boxes = PLAN["boxes"]
    result = {}
    for label, (a, b) in PLAN["sequences"].items():
        result[label] = {
            k: compare(frames[a], frames[b], box, 4 if k == "grid" else 2)
            for k, box in boxes.items()
        }
    for key, start in (("blueHighlight", 928), ("clarity", 1035)):
        result[key] = [
            [n, value, compare(frames[start], frames[n], boxes["grid"], 4)]
            for n, value in PLAN[key]
        ]
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path", type=Path)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    result = run(args.path.resolve())
    if args.check:
        reference = json.loads((HERE / "sunset-checks.json").read_text(encoding="utf-8"))
        if result != reference:
            sys.exit("Sunset check differs. Check the frame indices and decoder version.")
        print("Sunset checks verified")
    else:
        print("{\n" + ",\n".join(
            "  " + json.dumps(k) + ": " + json.dumps(v, separators=(",", ":"))
            for k, v in result.items()) + "\n}")
