"""Re-evaluate uploaded public references locally, without fetching or editing files.

Supply a directory containing <id>.raw or <id>.jpg with the bytes of each
public preview. The study uses the stored raster orientation, with no ICC
conversion or linearization. See README.md for the limitations.
"""
import argparse
import hashlib
import io
import json
from pathlib import Path

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
WEIGHTS = np.array([0.2126, 0.7152, 0.0722], dtype=float)


def checked_preview(path, frame):
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != frame['sha256']:
        raise ValueError(f"{frame['id']} 的文件已变，不能照搬取样框")
    with Image.open(io.BytesIO(raw)) as image:
        if list(image.size) != frame['size']:
            raise ValueError('尺寸与记录不符')
        return np.asarray(image.convert('RGB'))


def grid_digest(array):
    """Mean RGB for non-overlapping cells in 24 rows and columns, nearest integer."""
    ys, xs = [np.rint(np.linspace(0, n, 25)).astype(int) for n in array.shape[:2]]
    values = np.add.reduceat(array.astype(np.uint32), ys[:-1], axis=0)
    values = np.add.reduceat(values, xs[:-1], axis=1)
    area = np.outer(np.diff(ys), np.diff(xs))
    grid = np.round(values / area[..., None]).astype('uint8')
    return hashlib.sha256(grid.tobytes()).hexdigest()


def measure(rgb, rect):
    x, y, x2, y2 = rect
    h, w = rgb.shape[:2]
    if not (0 < x < x2 < w and 0 < y < y2 < h and min(x2-x, y2-y) >= 6):
        raise ValueError(f"框太小或不留像素余量 {rect} / {w}x{h}")
    pixels = rgb[y:y2, x:x2].astype(float)
    around = rgb[y-1:y2+1, x-1:x2+1].astype(float) @ WEIGHTS
    shifted = [around[j:j+y2-y, i:i+x2-x].mean() for i in range(3) for j in range(3)]
    vals = pixels @ WEIGHTS
    mean = pixels.mean(axis=(0, 1))
    fmt = lambda values: [round(float(v), 2) for v in values]
    return {
        "rgb": fmt(mean),
        "y": round(float(vals.mean()), 2),
        "p10_50_90": fmt(np.percentile(vals, [10, 50, 90], method="linear")),
        "yAtOnePixel": fmt([min(shifted), max(shifted)]),
        "nearWhitePct": round(float((pixels.min(axis=2) >= 250).mean())*100, 2),
        "brightChannelPct": round(float((pixels.max(axis=2) >= 250).mean())*100, 2)
    }


def main():
    arg = argparse.ArgumentParser(description=__doc__)
    arg.add_argument("dir", type=Path)
    arg.add_argument("ids", nargs="*")
    arg.add_argument("--check", action="store_true", help="compare with local measurements.json")
    opts = arg.parse_args()
    frames = {r["id"]: r for r in json.loads((HERE/"frames.json").read_text(encoding="utf-8"))}
    boxes = json.loads((HERE/"boxes.json").read_text(encoding="utf-8"))
    checks = json.loads((HERE/"measurements.json").read_text(encoding="utf-8")) if opts.check else {}
    results = {}
    for idx in opts.ids or boxes:
        if idx not in frames or idx not in boxes:
            raise ValueError(f"未选作分区复核的编号 {idx}")
        path = next((p for suffix in (".raw", ".jpg", ".jpeg", ".JPG", ".png", ".webp")
                     if (p := opts.dir/(idx + suffix)).is_file()), None)
        if not path:
            raise FileNotFoundError(f"{idx} 缺相同版本预览，请从图源核对，勿二次压缩")
        arr = checked_preview(path, frames[idx])
        if grid_digest(arr) != frames[idx]['grid24']:
            raise ValueError(f"{idx} 解码结果不同，先核对解码器")
        regions = {name: measure(arr, rect) for name, rect in boxes[idx].items()}
        if opts.check and regions != checks.get(idx):
            raise ValueError(f"{idx} 读数与留档不符")
        results[idx] = regions
    if opts.check:
        print(f"复核 {len(results)} 个图件，{sum(map(len,results.values()))} 个区域。")
    else:
        print("{\n" + ",\n".join('  "' + k + '":' + json.dumps(v, ensure_ascii=False, separators=(',', ':'))
                                for k, v in results.items()) + "\n}")


if __name__ == "__main__":
    main()
