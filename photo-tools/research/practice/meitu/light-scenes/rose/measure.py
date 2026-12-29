"""Read the six public JPEGs listed in sources.json. Print measurements to stdout."""
import argparse
import hashlib
import io
import json
import subprocess
from itertools import product
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parent
SOURCE = json.loads((ROOT / "sources.json").read_text(encoding="utf-8"))
PAD = 7
SHIFTS = tuple(product((-5, 0, 5), repeat=2))
JITTER = tuple(product((-2, 0, 2), repeat=2))


def fetch(f, args):
    # Only read a local file if explicitly named for this figure. Never write images.
    saved = args.folder / f"rose-{f['figure']}.jpg"
    if not saved.is_file() and not args.fetch:
        raise FileNotFoundError(f"Missing {saved.name}. Supply --folder or use --fetch to read the public JPEG.")
    data = saved.read_bytes() if saved.exists() else subprocess.check_output([
        "curl", "-fsSL", "--max-time", "30", "--max-filesize", "300000",
        "--proto", "=https", f["url"]])
    if len(data) != f["bytes"] or hashlib.sha256(data).hexdigest() != f["sha256"]:
        raise ValueError(f"Public source has changed: {f['url']}")
    with Image.open(io.BytesIO(data)) as im:
        if im.format != "JPEG" or list(im.size) != f["size"] or im.mode != "RGB":
            raise ValueError("Unexpected image format")
        return np.asarray(im)


def samples(rgb, f, box):
    x, y, r, b = box
    top, bottom = y + f["dy"] - PAD, b + f["dy"] + PAD
    left, right = x - PAD, r + PAD
    yy, xx = np.mgrid[top:bottom, left:right]
    x0, y0, x1, y1 = f["arrow"]
    u, v = xx - x0, yy - y0
    dx, dy = x1 - x0, y1 - y0
    t = np.clip((u * dx + v * dy) / (dx * dx + dy * dy), 0, 1)
    distance = np.hypot(u - t * dx, v - t * dy).min()
    if distance < 25 or left < 31 or right > 969 or y - PAD < 280 or b + PAD > 1041:
        raise ValueError("Sample too close to annotation or border")
    return rgb[top:bottom, left:right].astype(float), distance


def box_at(data, x=0, y=0):
    return data[PAD+y:y-PAD, PAD+x:x-PAD]


def luma(a):
    return a[..., 0] * .2126 + a[..., 1] * .7152 + a[..., 2] * .0722


def span(a):
    return np.ptp(a, axis=-1)


def value(v):
    return round(float(v), 3)


def mid(a):
    return value(np.median(a))


def limits(a):
    return [value(min(a)), value(max(a))]


def grad(a, x, y):
    return np.stack((box_at(a, x+1, y)-box_at(a, x-1, y),
                     box_at(a, x, y+1)-box_at(a, x, y-1)))


def alignment(ref, new):
    # Compare local edge directions ±4 pixels around the hand-read displacement.
    ref = grad(ref, 0, 0)
    norm = (ref * ref).sum()
    ranked = []
    for x, y in product(range(-4, 5), repeat=2):
        trial = grad(new, x, y)
        score = (trial * ref).sum() / np.sqrt((trial * trial).sum() * norm)
        ranked.append((float(score), x, y))
    ranked.sort(reverse=True)
    return [*ranked[0][1:], round(ranked[0][0], 6), round(ranked[1][0], 6)]


def labels(rgb):
    # Count pink label pixels, independently of the author's red arrows.
    counts = []
    for a, b in [(195, 259), (455, 543), (741, 806)]:
        s = rgb[1437:1466, a:b].astype(int)
        counts.append(int(((s[..., 0] - s[..., 1:].max(axis=-1)) > 35).sum()))
    # The largest white segment on this scanline belongs to the thumb.
    white = np.flatnonzero(rgb[1191, 110:964].min(axis=-1) > 230) + 110
    groups = np.split(white, np.flatnonzero(np.diff(white) > 1) + 1)
    longest = max(groups, key=len)
    return counts + [int(longest[0]), int(longest[-1])]


def stats(data):
    a = box_at(data)
    y = luma(a)
    r = a[..., 0]
    return [mid(y), mid(span(a)), *[mid(c) for c in a.transpose(2, 0, 1)],
            *[value((r >= t).mean() * 100) for t in (250, 253, 255)],
            value(np.percentile(y, 90) - np.percentile(y, 10))]


def range_check(data):
    # Same-size shifts reassess both the red-channel tail and local tonal spread.
    near, width = [], []
    for x, y in SHIFTS:
        a = box_at(data, x, y)
        near.append(100 * (a[..., 0] >= 250).mean())
        p10, p90 = np.percentile(luma(a), (10, 90))
        width.append(p90 - p10)
    return [*limits(near), *limits(width)]


def change(before, after):
    delta = box_at(after) - box_at(before)
    y = luma(delta)
    c = span(box_at(after)) - span(box_at(before))
    dy = luma(after) - luma(before)
    dc = span(after) - span(before)
    return [mid(y), *limits([mid(box_at(dy, x, z)) for x, z in SHIFTS]),
            *limits([mid(luma(box_at(after, x, z) - box_at(before))) for x, z in JITTER]),
            mid(c), *limits([mid(box_at(dc, x, z)) for x, z in SHIFTS]),
            *[mid(t) for t in delta.transpose(2, 0, 1)],
            mid(np.abs(delta).mean(axis=-1)),
            int(np.all(delta == 0, axis=-1).sum()), int(y.size)]


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--folder", type=Path, default=ROOT / "preview")
    cli.add_argument("--fetch", action="store_true", help="Read missing public JPEGs via HTTPS without saving them.")
    cli.add_argument("--check", action="store_true", help="Compare against readings.json instead of printing the full report.")
    args = cli.parse_args()
    panel, pixels, anchors = {}, {}, {}
    closest = 1e6
    for f in SOURCE["figures"]:
        n = f["figure"]
        image = fetch(f, args)
        if n in (5, 6, 7):
            panel[n] = labels(image)
        pixels[n], anchors[n] = {}, {}
        for group, target in [("boxes", pixels[n]), ("anchors", anchors[n])]:
            for name, coords in SOURCE[group].items():
                region, gap = samples(image, f, coords)
                target[name] = region if group == "boxes" else luma(region)
                closest = min(closest, gap)
        del image
    result = {
        "面板列": "色相、饱和度、明度标签红像素数，y=1191 最长白段起止 x（两端均计）",
        "面板": panel,
        "最小标注轴线距离_含七像素缓冲": value(closest),
        "位置列": "以图5为准，扣除预览下移量后，最佳水平偏移、垂直偏移、最高与次高梯度余弦",
        "位置": {n: {k: alignment(anchors[5][k], data)
                      for k, data in rows.items()} for n, rows in anchors.items() if n != 5},
        "单图列": "Y′中位、C中位、R/G/B中位、R≥250/253/255百分比、Y′第90与10百分位之差",
        "单图": {k: {n: stats(rows[k]) for n, rows in pixels.items()} for k in SOURCE["boxes"]},
        "移框列": "同移±5，R≥250百分比上下界、Y′第90与10百分位之差上下界",
        "移框": {k: {n: range_check(pixels[n][k]) for n in (5, 6, 7)}
                 for k in SOURCE["boxes"]},
        "变化列": "逐点ΔY′中位、同移±5范围、只移后图±2范围、逐点ΔC中位、同移±5范围、逐点ΔR/G/B中位、逐点三通道绝对差均值的中位、逐点三通道全相同点数、点数",
        "变化": {k: {f"{a}→{b}": change(pixels[a][k], pixels[b][k])
                   for a, b in [(3, 4), (4, 5), (5, 6), (5, 7), (6, 7),
                                (3, 8), (5, 8), (6, 8), (7, 8)]}
               for k in SOURCE["boxes"]}}
    serialized = json.dumps(result, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
    if args.check:
        if json.loads(serialized) != json.loads((ROOT / "readings.json").read_text(encoding="utf-8")):
            raise ValueError("Rose measurements changed.")
        print("Rose controls, alignment, and measurements match.")
    else:
        print(serialized)


if __name__ == "__main__":
    main()
