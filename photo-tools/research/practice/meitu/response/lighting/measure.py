#!/usr/bin/env python3
"""离线复算美图公开示例。只读图片和同目录的两个 JSON，结果写到标准输出。

python3 -B measure.py 教程截图目录
python3 -B measure.py --full 教程截图目录
python3 -B measure.py --all --refit 教程截图目录
文件名任意，按 evidence.json 的 SHA-256 识别，目录只看第一层。
依赖 NumPy、Pillow（含 WebP 解码）。重新拟合配准时另需 SciPy。
"""

import argparse
import hashlib
import io
import json
from pathlib import Path

import numpy as np
from PIL import Image


HERE = Path(__file__).resolve().parent
OFFSETS = [(dy, dx) for dy in (-2, 0, 2) for dx in (-2, 0, 2)]
# 以截图内照片的上下边缘作配准初值。末端不含在内。
FLASH_EDGES = {3: (20, 1089), 8: (23, 1052), 4: (41, 1060), 5: (41, 1060),
               9: (31, 1054), 7: (112, 1123)}


def read_images(paths, required):
    """图像未通过摘要、尺寸和帧数核对就不进入比较。"""
    by_hash = {rec["sha256"]: key for key, rec in required.items()}
    found = {}
    for root in paths:
        if not root.exists():
            raise ValueError(f"输入路径不存在 {root}")
        for path in root.iterdir() if root.is_dir() else (root,):
            if not path.is_file():
                continue
            with path.open("rb") as stream:
                digest = hashlib.sha256()
                for chunk in iter(lambda: stream.read(131072), b""):
                    digest.update(chunk)
                key = by_hash.get(digest.hexdigest())
                if key is None or key in found:
                    continue
                stream.seek(0)
                data = stream.read()
            info = required[key]
            if hashlib.sha256(data).hexdigest() != info["sha256"]:
                raise ValueError(f"文件已变化 {path}")
            with Image.open(io.BytesIO(data)) as src:
                if list(src.size) != info["size"] or getattr(src, "n_frames", 1) != info["n"]:
                    raise ValueError(f"尺寸或帧数不符 {path}")
                found[key] = np.asarray(src.convert("RGB"), dtype=np.float32)
    missing = [f"{k[0]} 图 {k[1]}" for k in required if k not in found]
    if missing:
        raise ValueError("缺少原文件或 SHA-256 不同，见 evidence.json 中的图号 "
                         + "、".join(missing))
    return found


def luma(rgb):
    return .2126 * rgb[..., 0] + .7152 * rgb[..., 1] + .0722 * rgb[..., 2]


def refit(a, b, bounds_a, bounds_b, panels):
    from scipy.ndimage import gaussian_filter, map_coordinates
    from scipy.optimize import least_squares

    def edge(image, scale):
        y = luma(image)
        hp = gaussian_filter(y, 1.6 * scale) - gaussian_filter(y, 5 * scale)
        energy = gaussian_filter(hp ** 2, 6 * scale)
        return (hp / np.sqrt(4 + energy)).astype(float)

    h, w = a.shape[:2]
    sy = sx = (bounds_b[1] - bounds_b[0]) / (bounds_a[1] - bounds_a[0])
    dy = bounds_b[0] - sy * bounds_a[0]
    dx = (b.shape[1] - sx * w) / 2
    y, x = np.mgrid[int(.10*h):int(.61*h):5, 24:w-25:5].astype(float)
    for scale in ([1] if panels else [4, 1]):
        ref = edge(a, scale)[y.astype(int), x.astype(int)]
        target = edge(b, scale)

        def sample(z):
            ya = y * (sy + .001*z[2]) + dy + z[0]
            xa = x * (sx + .001*z[3]) + dx + z[1]
            return map_coordinates(target, [ya, xa], order=1)

        fit = least_squares(lambda z: (sample(z) - ref).ravel(), np.zeros(4),
                            loss="soft_l1", f_scale=.25, max_nfev=18)
        corr = np.corrcoef(ref.ravel(), sample(fit.x).ravel())[0, 1]
        dy, dx = dy + fit.x[0], dx + fit.x[1]
        sy, sx = sy + .001*fit.x[2], sx + .001*fit.x[3]
    return [dy, dx, sy, sx, corr]


def indices(shape, transform, box):
    dy, dx, sy, sx, _ = transform
    left, top, right, bottom = box
    y = np.arange(top, bottom) * sy + dy
    x = np.arange(left, right) * sx + dx
    if y[0] < 2 or x[0] < 2 or y[-1] >= shape[0]-2.5 or x[-1] >= shape[1]-2.5:
        raise ValueError("平移取样越界")
    return y, x


def region(images, transforms, box):
    pixels, limits = [], []
    for image, transform in zip(images, transforms):
        y, x = indices(image.shape, transform, box)
        medians = []
        for v, u in OFFSETS:
            yy, xx = np.rint(y + v).astype(int), np.rint(x + u).astype(int)
            p = image[np.ix_(yy, xx)].reshape(-1, 3)
            if v == u == 0:
                pixels.append(p)
            medians.append(np.median(luma(p)))
        limits.append([round(float(n), 2) for n in (min(medians), max(medians))])

    def med(values):
        return [round(float(np.median(value)), 2) for value in values]

    levels = [luma(p) for p in pixels]
    return {
        "box": box,
        "medianY": med(levels),
        "medianSpan": med(np.ptp(p, axis=1) for p in pixels),
        "medianRB": med(p[:, 0] - p[:, 2] for p in pixels),
        "highAny": [round(float(100*(p.max(axis=1) >= 250).mean()), 2) for p in pixels],
        "stepY": med(b - a for a, b in zip(levels, levels[1:])),
        "fromFirstY": med(v - levels[0] for v in levels),
        "q95Y": [round(float(np.percentile(v, 95)), 2) for v in levels],
        "medianYMinMax": limits,
    }


def counts(values, threshold):
    # 各幅可以独立挪动。两张 80 都须在最不利偏移下跨过阈值。
    low, high = values.min(axis=1), values.max(axis=1)
    mid_low, mid_high = low[1:3].min(axis=0), high[1:3].max(axis=0)
    up1, up2 = mid_low - high[0] > threshold, low[3] - mid_high > threshold
    down1, down2 = low[0] - mid_high > threshold, mid_low - high[3] > threshold
    up, down = up1 & up2, down1 & down2
    turn = (up1 & down2) | (down1 & up2)
    return [int(v.sum()) for v in (up, down, turn, ~(up | down | turn))]


def tile_stats(images, transforms, spec):
    size = spec["tileSize"]
    values = []
    for n in spec["sourceOrder"]:
        lum = luma(images["flash", n])
        y, x = indices(lum.shape, transforms[n], spec["region"])
        y, x = np.rint(y).astype(int), np.rint(x).astype(int)
        shape = (len(y)//size, size, len(x)//size, size)
        values.append([np.median(lum[np.ix_(y+v, x+u)].reshape(shape), axis=(1, 3))
                       .ravel() for v, u in OFFSETS])
    stack = np.stack(values)
    if stack.shape != (4, 9, spec["total"]):
        raise ValueError("小块数量或图序不符")
    centre = stack[:, 4, :]

    def quantiles(x):
        return [round(float(n), 3) for n in np.percentile(x, [0, 10, 50, 90, 95, 99, 100])]

    change = centre[3] - centre[0]
    return {
        "centre": [counts(stack[:, 4:5], t) for t in spec["thresholds"]],
        "shifted": [counts(stack, t) for t in spec["thresholds"]],
        "controlAbsQ": quantiles(abs(centre[1] - centre[2])),
        "swingAbsQ": quantiles(abs(change)),
        "deltaQ": quantiles(change),
    }


def measure(record, sources, orders, do_refit):
    kind = record["id"]
    ids = [record["order"].index(n) for n in orders] if kind == "flash" else list(range(len(orders)))
    images = [sources[kind, n] for n in orders]
    if "crops" in record:
        images = [image[t:b, l:r] for image, (l, t, r, b) in zip(images, record["crops"])]
    transforms = [record["register"][i] for i in ids]
    if do_refit:
        bounds = [(0, len(im)) for im in images]
        if kind == "flash":
            bounds = [FLASH_EDGES[n] for n in orders]
        if kind == "local":
            bounds = [(47, 589), (0, 542)]
        ref = orders.index(8) if kind == "flash" else 0
        transforms = [
            [0, 0, 1, 1, 1] if j == ref else
            refit(images[ref], im, bounds[ref], bounds[j], "crops" in record)
            for j, im in enumerate(images)
        ]
    result = {"id": kind, "order": orders, "register": np.round(transforms, 12).tolist(),
              "regions": {}}
    differences = {}
    for name, expected in record["regions"].items():
        actual = region(images, transforms, expected["box"])
        result["regions"][name] = actual
        for field, value in actual.items():
            if field == "box" or (field == "fromFirstY" and ids[0] != 0):
                continue
            subset = ids[:-1] if field == "stepY" else ids
            target = np.array(expected[field])[subset]
            drift = np.max(np.abs(target - value))
            if drift > 0:
                differences[f"{name}/{field}"] = round(float(drift), 3)
    # 四图模式的首图是 45，故不与正文入口图的 fromFirstY 混比。
    if kind == "flash":
        l, t, r, b = record["repeat80"]["box"]
        a, c = [sources[kind, n][t:b, l:r] for n in (4, 5)]
        check = {"box": [l, t, r, b], "pixelCount": a.size//3,
                 "unchanged": int((a == c).all(axis=2).sum()),
                 "absYq95": float(np.percentile(abs(luma(a) - luma(c)), 95))}
        result["repeat80"] = check
        if check != record["repeat80"]:
            differences["repeat80"] = "见 repeat80"
    result["maxFieldDifferences"] = differences
    return result


def self_test(spec):
    # 纯数组校验，不需要任何截图。每列验证一种边界情形。
    z = np.array([[0, 50, 0, 40, 0, 0], [10, 35, 20, 10, 5, 7],
                  [12, 36, 18, 12, 6, 20], [21, 18, 1, 32, 12, 18]], dtype=float)
    grid = np.repeat(z[:, None, :], 9, axis=1)
    if counts(grid, 5) != [1, 1, 2, 2]:
        raise ValueError("阈值或同值复核失败")
    grid[0, 0, 0] = 6
    if counts(grid, 5) != [0, 1, 2, 3]:
        raise ValueError("独立平移复核失败")
    if spec["sourceOrder"] != [8, 4, 5, 9]:
        raise ValueError("图号与 45、80 A、80 B、100 顺序不符")
    for row in spec["centre"] + spec["shifted"]:
        if sum(row) != spec["total"]:
            raise ValueError("小块统计合计不符")
    print("数组与记录结构校验通过，未读取截图。")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("inputs", nargs="*", type=Path, help="原始截图目录或文件列表")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--full", action="store_true", help="含图 3、7，共六张闪光灯截图")
    group.add_argument("--all", action="store_true", help="含其他来源的全部分区")
    parser.add_argument("--refit", action="store_true", help="按图像重新拟合分区配准，需 SciPy")
    parser.add_argument("--self-test", action="store_true", help="只做数组自检，无需截图")
    args = parser.parse_args()
    references = json.loads((HERE / "regions.json").read_text(encoding="utf-8"))
    spec = references["flashTiles"]
    if args.self_test:
        self_test(spec)
        return
    if not args.inputs:
        parser.error("请给出截图目录或文件路径。仅检查算法可用 --self-test。")
    manifest = json.loads((HERE / "evidence.json").read_text(encoding="utf-8"))
    files = {(src["id"], im["order"]): im for src in manifest["sources"] for im in src["files"]}
    flash = next(rec for rec in references["measurements"] if rec["id"] == "flash")
    records = references["measurements"] if args.all else [flash]
    plans = [(rec, rec["order"] if args.full or args.all else spec["sourceOrder"]) for rec in records]
    keys = [(rec["id"], n) for rec, orders in plans for n in orders]
    images = read_images(args.inputs, {key: files[key] for key in keys})
    metrics = [measure(rec, images, orders, args.refit) for rec, orders in plans]
    # 小块实验最初就是用已公布的六位小数坐标做的，两个模式均沿用这套坐标。
    tiles = tile_stats(images, dict(zip(flash["order"], flash["register"])), spec)
    tile_diff = [key for key, value in tiles.items() if value != spec[key]]
    output = {"matchedFiles": len(images), "refit": args.refit, "measurements": metrics,
              "flashTiles": tiles, "tileDifferences": tile_diff}
    print(json.dumps(output, ensure_ascii=False, indent=2))
    if tile_diff or any(item["maxFieldDifferences"] for item in metrics):
        raise SystemExit(1)


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, ImportError) as exc:
        raise SystemExit(str(exc)) from exc
