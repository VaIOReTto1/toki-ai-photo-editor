#!/usr/bin/env python3
"""Verify alignment and characterize consecutive changes in local, silent recordings."""
import argparse
import json
from pathlib import Path
import subprocess as sp
import numpy as np
from measure import HERE, selection, verify_video

# All windows are inside the photograph. Excludes the inset controls, captions and logos.
WINDOW = {
    "duo": [36, 212, 680, 633],
    "hat": [21, 339, 669, 359], "flower": [232, 418, 586, 532],
    "blossom": [108, 335, 822, 945], "sunset": [555, 252, 505, 181]
}
Y = np.array([.2126, .7152, .0722])


def check_stream(source, path):
    verify_video(path, source)
    frames = sorted({z[0] for s in source["steps"] for z in (s["path"][0], s["path"][-1])})
    w, h = source["size"]
    command = ["ffmpeg", "-nostdin", "-v", "error", "-threads", "2", "-filter_threads", "1",
               "-protocol_whitelist", "file,pipe", "-i", str(path), "-map", "0:v:0", "-an",
               "-vf", "select=" + selection(frames), "-fps_mode", "passthrough",
               "-pix_fmt", "rgb24", "-f", "rawvideo", "pipe:1"]
    with sp.Popen(command, stdin=sp.DEVNULL, stdout=sp.PIPE) as p:
        for f in frames:
            frame = np.frombuffer(p.stdout.read(w * h * 3), dtype=np.uint8).reshape(h, w, 3)
            yield f, frame
        if p.stdout.read(1) or p.wait() != 0:
            raise RuntimeError("Unexpected decoder output")


def sub(im, box):
    x, y, w, h = box
    return im[y:y+h, x:x+w].astype(float)


def gradients(rgb, box):
    level = sub(rgb, box) @ Y
    # Hold the sampling lattice fixed. Evaluate both axes in [-2,2] before accepting alignment.
    vv = []
    for dy in range(-2, 3):
        for dx in range(-2, 3):
            x, y = 6 + dx, 6 + dy
            patch = level[y-2:y-2 + level.shape[0]-8, x-2:x-2 + level.shape[1]-8]
            v = np.stack([patch[2:-2:4, 4::4] - patch[2:-2:4, :-4:4],
                          patch[4::4, 2:-2:4] - patch[:-4:4, 2:-2:4]])
            v = v.ravel()
            vv.append(v / max(np.linalg.norm(v), 1e-9))
    return np.stack(vv).astype(np.float32)


def stats(rgb, box):
    z = sub(rgb, box)
    l = z @ Y
    r, g, b = z.mean(axis=(0, 1))
    edge = np.logical_or(z <= 2, z >= 253)
    return np.array([l.mean(), np.ptp(z, axis=-1).mean(), r - b, g - (r + b) * .5,
                     np.mean(edge.any(axis=-1)) * 100])


def match(g1, g2):
    cos = g2 @ g1[12]
    best, second = np.argsort(-cos)[:2].tolist()
    return [best % 5 - 2, best // 5 - 2, round(float(cos[12]), 4), round(float(cos[second]), 4)]


def tidy(a):
    return np.round(a, 2).tolist()


def analyze(key, source, path):
    data, geometry = {}, {}
    for f, rgb in check_stream(source, path):
        geometry[f] = gradients(rgb, WINDOW[key])
        data[f] = np.stack([stats(rgb, rect) for rect in source["regions"].values()])
    steps = source["steps"]
    edges = []
    for i, s in enumerate(steps):
        a, b = s["path"][0][0], s["path"][-1][0]
        next_step = steps[i + 1]["path"][0][0] if i + 1 < len(steps) else None
        item = {"control": s["control"], "at": [a, b], "match": match(geometry[a], geometry[b]),
                "before": tidy(data[a]), "delta": tidy(data[b] - data[a])}
        if next_step is not None:
            item["handover"] = {"at": [b, next_step], "match": match(geometry[b], geometry[next_step]),
                                "delta": tidy(data[next_step] - data[b])}
        edges.append(item)
    return {"regions": list(source["regions"]), "window": WINDOW[key], "sequence": edges}


def main():
    panels = json.loads((HERE / "panels.json").read_text(encoding="utf-8"))
    p = argparse.ArgumentParser(description=__doc__)
    for name in panels:
        p.add_argument("--" + name, type=Path)
    p.add_argument("--check", action="store_true")
    args = p.parse_args()
    out = {k: analyze(k, v, getattr(args, k).resolve()) for k, v in panels.items() if getattr(args, k)}
    if not out:
        p.error("Specify at least one local silent recording")
    if args.check:
        expected = json.loads((HERE / "sequence.json").read_text(encoding="utf-8"))
        for k in out:
            if out[k] != expected[k]:
                raise ValueError(f"{k}: check the decoder and source")
            print(k, "matches")
    else:
        print(json.dumps(out, ensure_ascii=False, separators=(",", ":")))


if __name__ == "__main__":
    main()
