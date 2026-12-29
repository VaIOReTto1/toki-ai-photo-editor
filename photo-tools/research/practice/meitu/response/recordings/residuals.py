#!/usr/bin/env python3
"""Compare observed regional changes with a one-step approximation, on measurements only."""
import argparse
import json
import subprocess
from pathlib import Path
import numpy as np
from analysis import check_stream, Y, sub
from measure import HERE

# No upscaling. For each comparison, only unmodified, decoded regions enter the estimator.
# The estimator never sees the end frame. Earlier operations have been baked into the start.
NODE = """
const fs=require('node:fs')
const {preview}=require('../../../../../phone/meitu-preview.cjs')
const [name,amount]=process.argv.slice(1)
const b=fs.readFileSync(0)
const input={width:b.length/3,height:1,channels:3}
for(const p of ['mild','base','strong']){
    const rgb=preview(b,input,{[name]:+amount},p)
    process.stdout.write(rgb)
}
"""


def read_regions(frame, source):
    return [sub(frame, box).astype(np.uint8).reshape(-1, 3) for box in source["regions"].values()]


def region_metric(v):
    z = v.astype(float)
    return np.column_stack([z @ Y, np.ptp(z, axis=1), z[:, 0] - z[:, 2],
                            z[:, 1] - (z[:, 0] + z[:, 2]) / 2]).mean(axis=0)


def predict(regions, k, v):
    batch = np.concatenate(regions, axis=0)
    result = subprocess.check_output(["node", "-e", NODE, k, str(v)], input=batch.tobytes(), cwd=HERE)
    offsets = np.cumsum([len(z) for z in regions])[:-1]
    return [np.split(z, offsets) for z in np.frombuffer(result, dtype=np.uint8).reshape(3, len(batch), 3)]


def study(source, fpath):
    measurements, out = {}, []
    for i, x in check_stream(source, fpath):
        measurements[i] = read_regions(x, source)
    for op in source["steps"]:
        k = op["control"]
        if k in ("锐化", "结构", "清晰度", "智能补光", "色调分离-高光-蓝色") or op["lastReading"] != "held":
            continue
        a, initial = op["path"][0]
        b, end = op["path"][-1]
        if initial != 0:
            raise ValueError("Need an explicit zero reference")
        before = measurements[a]
        predictions = predict(before, k, end)
        base = np.stack([region_metric(zone) for zone in before])
        data = [np.stack([region_metric(zone) for zone in regions]) - base
                for regions in [measurements[b], *predictions]]
        out.append({"control": k, "frames": [a, b], "setting": end,
                    "regions": {label: [row[j].round(2).tolist() for row in data]
                                for j, label in enumerate(source["regions"])}})
    return out


def main():
    sources = json.loads((HERE / "panels.json").read_text(encoding="utf-8"))
    ap = argparse.ArgumentParser(description=__doc__)
    for k in sources:
        ap.add_argument("--" + k, type=Path)
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()
    results = {k: study(s, getattr(args, k).resolve()) for k, s in sources.items() if getattr(args, k)}
    if not results:
        ap.error("Specify one or more local silent clips")
    if args.check:
        old = json.loads((HERE / "residuals.json").read_text(encoding="utf-8"))
        for k, rows in results.items():
            if old[k] != rows:
                raise ValueError(k + ": measurement differs")
            print(k, len(rows), "matched")
    else:
        print(json.dumps(results, ensure_ascii=False, separators=(",", ":")))


if __name__ == "__main__":
    main()
