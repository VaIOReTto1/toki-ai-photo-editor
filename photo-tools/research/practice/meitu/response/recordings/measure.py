#!/usr/bin/env python3
"""Measure selected panels in local silent Meitu recordings. Read-only."""
import argparse
import colorsys
import hashlib
import json
from fractions import Fraction
from pathlib import Path
import subprocess as sp
import sys

HERE = Path(__file__).resolve().parent


def command(*args):
    return sp.check_output(args, stdin=sp.DEVNULL)


def verify_video(path, source):
    if not path.is_file():
        raise ValueError(f"Missing local file {path}")
    probe = json.loads(command(
        "ffprobe", "-v", "error", "-protocol_whitelist", "file,pipe", "-show_entries",
        "stream=codec_type,width,height,codec_name,r_frame_rate", "-of", "json", str(path)))
    streams = probe["streams"]
    if len(streams) != 1 or streams[0]["codec_type"] != "video":
        raise ValueError("Use a silent file with one video stream")
    stream = streams[0]
    if [stream["width"], stream["height"]] != source["size"] or Fraction(stream["r_frame_rate"]) != source["fps"]:
        raise ValueError("Video frame size or frame rate differs from the source")
    if stream["codec_name"] != "h264":
        raise ValueError("Expected the original H.264 stream")
    encoded = command("ffmpeg", "-nostdin", "-v", "error", "-protocol_whitelist", "file,pipe",
                      "-i", str(path), "-map", "0:v:0", "-an", "-c:v", "copy", "-bsf:v",
                      "h264_mp4toannexb", "-f", "h264", "pipe:1")
    if hashlib.sha256(encoded).hexdigest() != source["videoSha256"]:
        raise ValueError("The video stream changed. Check the panels and time codes before measuring.")


def selection(ids):
    if len(ids) <= 12:
        return "+".join(f"eq(n\\,{i})" for i in ids)
    mid = len(ids) // 2
    return f"({selection(ids[:mid])})+({selection(ids[mid:])})"


def region_stats(rgb, stride, box):
    x, y, w, h = box
    starts = range(stride * y + 3 * x, stride * (y + h) + 3 * x, stride)
    means = [round(sum(sum(rgb[i + c:i + c + 3 * w:3]) for i in starts) / (w * h), 3)
             for c in (0, 1, 2)]
    r, g, b = means
    y_prime = .2126 * r + .7152 * g + .0722 * b
    chroma = max(means) - min(means)
    hue = 360 * colorsys.rgb_to_hsv(r, g, b)[0]
    return [r, g, b, y_prime, chroma, hue]


def measure(path, source):
    verify_video(path, source)
    ids = set()
    for s in source["steps"]:
        ids.update(f for f, _ in s["path"])
        ids.update(s["startSamples"] + s["endSamples"])
        for _, win in s.get("windows", []):
            ids.update(win)
    for a, b, _ in source["checks"]:
        ids.update((a, b))
    ids = sorted(ids)
    w, h = source["size"]
    if min(ids) < 0 or max(ids) >= source["frameCount"]:
        raise ValueError("Invalid frame index")
    for x, y, bw, bh in source["regions"].values():
        if min(x, y) < 0 or min(bw, bh) <= 0 or x + bw > w or y + bh > h:
            raise ValueError("Invalid sampling region")
    data = {}
    args = ["ffmpeg", "-nostdin", "-v", "error", "-threads", "2", "-filter_threads", "1",
            "-protocol_whitelist", "file,pipe", "-i", str(path), "-map", "0:v:0", "-an",
            "-vf", "select=" + selection(ids), "-fps_mode", "passthrough",
            "-pix_fmt", "rgb24", "-f", "rawvideo", "pipe:1"]
    with sp.Popen(args, stdin=sp.DEVNULL, stdout=sp.PIPE) as proc:
        for index in ids:
            rgb = proc.stdout.read(3 * w * h)
            if len(rgb) != 3 * w * h:
                raise RuntimeError(f"Missing frame {index}")
            data[index] = {k: region_stats(rgb, 3 * w, box) for k, box in source["regions"].items()}
        if proc.stdout.read(1) or proc.wait() != 0:
            raise RuntimeError("Unexpected decoder output")
    return data


def summarize(source, data):
    def change(i, j, keys):
        out = {}
        for k in keys:
            d = [a - b for a, b in zip(data[j][k], data[i][k])]
            d[-1] = (d[-1] + 180) % 360 - 180
            out[k] = [round(v, 2) for v in d]
        return out

    def drift(indices):
        if len(indices) < 2:
            return None
        def width(k, c):
            readings = [data[f][k][c] for f in indices]
            return max(readings) - min(readings)
        return [round(max(width(k, c) for k in source["regions"]), 2) for c in (3, 4)]

    rows = []
    for step in source["steps"]:
        i = step["path"][0][0]
        j = step["path"][-1][0]
        a, b = step["startSamples"], step["endSamples"]
        if i not in a or j not in b:
            raise ValueError(f"Missing sample at the chosen endpoint for {step['control']}")
        if step["lastReading"] == "held" and (len(set(b)) < 3 or (max(b) - min(b)) * 5 < source["fps"]):
            raise ValueError(f"Insufficient end samples for {step['control']}")
        rows.append(dict(
            control=step["control"], frames=[i, j], change=change(i, j, source["regions"]),
            driftStart=drift(a), driftEnd=drift(b),
            path=[[f, round(f / source["fps"], 3), val, change(i, f, step["watch"])]
                  for f, val in step["path"]]))
        for value, indices in step.get("windows", []):
            if len(set(indices)) < 3 or (max(indices) - min(indices)) * 5 < source["fps"]:
                raise ValueError(f"Window too short: {indices}")
            for f in indices:
                if f in dict(step["path"]) and dict(step["path"])[f] != value:
                    raise ValueError(f"Different settings at {f}")
            rows[-1].setdefault("windows", []).append({
                "value": value, "frames": indices, "drift": drift(indices),
                "change": change(i, indices[len(indices)//2], source["regions"])
            })
    checks = [[i, j, change(i, j, source["regions"])] for i, j, _ in source["checks"]]
    return {"steps": rows, "checks": checks}


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--hat", type=Path, help="Local silent video of the portrait")
    ap.add_argument("--flower", type=Path, help="Local silent video of the flowers")
    ap.add_argument("--sunset", type=Path, help="Local silent video of the sunset")
    ap.add_argument("--blossom", type=Path, help="Local silent video of the blossoms")
    ap.add_argument("--duo", type=Path, help="Local silent video of the two people")
    ap.add_argument("--check", action="store_true", help="Compare with the archived results")
    args = ap.parse_args()
    if not any([args.hat, args.flower, args.blossom, args.sunset, args.duo]):
        ap.error("Specify at least one of --hat, --flower, --sunset, --blossom, --duo")
    panels = json.loads((HERE / "panels.json").read_text(encoding="utf-8"))
    results = {}
    for key in panels:
        path = getattr(args, key)
        if path is None:
            continue
        source = panels[key]
        results[key] = summarize(source, measure(path.resolve(), source))
    if args.check:
        expected = json.loads((HERE / "results.json").read_text(encoding="utf-8"))
        for key, obs in results.items():
            if obs != expected[key]:
                print(f"{key} differs. Compare the RGB decoder and the input stream.", file=sys.stderr)
                return 1
            print(f"{key} matches. {len(obs['steps'])} operations, {len(obs['checks'])} checks.")
    else:
        print(json.dumps(results, ensure_ascii=False, separators=(",", ":")))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
