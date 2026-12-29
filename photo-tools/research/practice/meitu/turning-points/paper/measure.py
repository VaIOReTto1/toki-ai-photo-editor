"""Read-only analysis of the three public previews listed in sources.json."""
import hashlib
import io
import json
import subprocess
from itertools import combinations, product
from pathlib import Path

import numpy as np
from PIL import Image

SOURCES = json.loads(Path(__file__).with_name("sources.json").read_text(encoding="utf-8"))
PAD = 6


def read(f):
    data = subprocess.check_output([
        "curl", "--proto", "=https", "-fsSL", "--max-time", "45", "--max-filesize",
        "160000", f["url"]])
    if len(data) != f["bytes"] or hashlib.sha256(data).hexdigest() != f["sha256"]:
        raise ValueError(f"Public figure {f['figure']} differs from the inspected JPEG")
    with Image.open(io.BytesIO(data)) as picture:
        if picture.format != "JPEG" or picture.mode != "RGB" or list(picture.size) != f["size"]:
            raise ValueError("Unexpected image format")
        return np.asarray(picture)


def region(rgb, coordinates, dy):
    x, y, x2, y2 = coordinates
    if min(x, y) <= PAD or x2 + PAD >= 386 or y2 + PAD >= 458:
        raise ValueError("Box too near a caption or the edge")
    return rgb[y+dy-PAD:y2+dy+PAD, x-PAD:x2+PAD].astype(float)


def at(a, x=0, y=0):
    return a[PAD+y:y-PAD, PAD+x:x-PAD]


def yprime(rgb):
    return rgb[..., 0] * .2126 + rgb[..., 1] * .7152 + rgb[..., 2] * .0722


def edges(y, x, z):
    return np.stack([at(y, x+1, z)-at(y, x-1, z), at(y, x, z+1)-at(y, x, z-1)])


def register(ref, other):
    a = edges(yprime(ref), 0, 0)
    b = yprime(other)
    norm = (a * a).sum()
    scores = []
    for x, z in product(range(-4, 5), repeat=2):
        v = edges(b, x, z)
        scores.append((float((a*v).sum()/np.sqrt(norm*(v*v).sum())), x, z))
    scores.sort(reverse=True)
    return [*scores[0][1:], round(scores[0][0], 6), round(scores[1][0], 6)]


def rounded(n):
    return round(float(n), 3)


def middle(data):
    return rounded(np.median(data)) if data.size else None


def tone(rgb):
    r, g, b = rgb.transpose(2, 0, 1)
    c = np.ptp(rgb, axis=-1)
    peak = np.max(rgb, axis=-1)
    d = np.maximum(c, 1)
    h = np.where(peak == r, (g-b)/d, np.where(peak == g, 2+(b-r)/d, 4+(r-g)/d))
    return (60*h+180) % 360 - 180


def stats(rgb):
    p = at(rgb)
    y, c = yprime(p), np.ptp(p, axis=-1)
    return [middle(y), middle(c), *[middle(channel) for channel in p.transpose(2, 0, 1)],
            middle(tone(p)[c >= 24]), rounded(100*(c >= 24).mean()),
            rounded(100*(p[..., 0] >= 250).mean())]


def delta(a, b):
    y = yprime(b) - yprime(a)
    ca, cb = np.ptp(a, axis=-1), np.ptp(b, axis=-1)
    dh = (tone(b) - tone(a) + 180) % 360 - 180
    min_c = np.minimum(ca, cb)
    valid = min_c >= 24
    return [middle(y), middle(cb-ca), *[middle(ch) for ch in (b-a).transpose(2, 0, 1)],
            middle(dh[valid]), rounded(100*valid.mean()),
            *[middle(dh[min_c >= threshold]) for threshold in (16, 40)],
            rounded(100*(y > 0).mean()), rounded(100*(cb > ca).mean())]


def moves(a, b, common):
    size = 3 if common else 1
    series = []
    for x, z in product((-size, 0, size), repeat=2):
        obs = delta(at(a, x, z) if common else at(a), at(b, x, z))
        series.append([obs[0], obs[1], obs[5]])
    bounds = []
    for row in zip(*series):
        bounds.append([min(row), max(row)] if None not in row else None)
    return bounds


def same_light(a, b):
    # A second look at the two patches with almost equal starting Y-prime.
    out = {}
    for lo, hi in ((64, 66), (62, 68), (60, 70)):
        shifts = []
        for x, z in product((-3, 0, 3), repeat=2):
            start = at(a, x, z)
            end = at(b, x, z)
            y = yprime(start)
            valid = (y >= lo) & (y < hi)
            if not valid.any():
                raise ValueError("Empty starting band")
            d = delta(start[valid][:, None, :], end[valid][:, None, :])
            change = end[valid] - start[valid]
            means = change.mean(axis=0)
            terms = means * np.array([.2126, .7152, .0722])
            if abs(terms.sum()-yprime(change).mean()) > 1e-9:
                raise ValueError("Luma decomposition failed")
            shifts.append([int(valid.sum()), middle(y[valid]), *d[:6],
                           *[rounded(v) for v in terms], rounded(terms.sum())])
        out[f"[{lo},{hi})"] = {
            "原位": shifts[4],
            "移框": [[min(axis), max(axis)] for axis in zip(*shifts)]}
    return out


def rgb_overlap(a, b, lo, hi, x=0, y=0):
    # Occupied RGB triplets and their multiplicities in the two initial patches.
    colors, counts, summary = [], [], []
    for img in (a, b):
        pix = at(img, x, y)
        yy = yprime(pix)
        sample = pix[(yy >= lo) & (yy < hi)].astype(np.int16)
        vals, count = np.unique(sample, axis=0, return_counts=True)
        colors.append(vals)
        counts.append(count)
        summary.append({"points": len(sample), "unique": len(vals),
                        "medianRGB": np.median(sample, axis=0).tolist(),
                        "minRGB": sample.min(axis=0).tolist(),
                        "maxRGB": sample.max(axis=0).tolist(),
                        "C10_50_90": np.percentile(np.ptp(sample, axis=1), [10,50,90]).tolist()})
    da, db = [np.full(len(c), 256, dtype=np.int16) for c in colors]
    match = (256, 0, 0)
    for j in range(0, len(da), 64):
        dist = np.max(np.abs(colors[0][j:j+64, None, :]-colors[1][None, :, :]), axis=-1)
        da[j:j+64] = dist.min(axis=1)
        np.minimum(db, dist.min(axis=0), out=db)
        ai, bi = np.unravel_index(dist.argmin(), dist.shape)
        match = min(match, (int(dist[ai, bi]), j+int(ai), int(bi)))
    for k, dmin in enumerate((da, db)):
        summary[k]["nearestMedian"] = middle(np.repeat(dmin, counts[k]))
        summary[k]["covered"] = [int(counts[k][dmin <= t].sum()) for t in (0,1,3,5,10)]
    return {"minimum": match[0], "example": [colors[i][match[i+1]].tolist() for i in (0,1)],
            "commonRGB": int((da == 0).sum()), "groups": summary}


def overlap_check(patches):
    out = {}
    for lo, hi in [(0,256), (64,66), (62,68), (60,70)]:
        trial = [rgb_overlap(patches["下方翻边"], patches["右上平纸"], lo, hi, x, y)
                 for x,y in product((-3,0,3), repeat=2)]
        report = trial[4]
        for key in ("minimum", "commonRGB"):
            values = [t[key] for t in trial]
            report[key+"_shift"] = [min(values),max(values)]
        out[f"[{lo},{hi})"] = report
    return out


def color_groups(patch):
    colors = patch.reshape(-1,3).astype(np.int16)
    groups = {}
    for i, rgb in enumerate(colors):
        groups.setdefault(tuple(map(int, rgb)), []).append(i)
    return groups


def common_colors(patches):
    # Select the two patches by number of shared initial RGBs only.
    names = list(SOURCES["boxes"])[:6]
    trial = {k:set(color_groups(at(patches[17][k]))) for k in names}
    pairs = {a+"与"+b:len(trial[a] & trial[b]) for a,b in combinations(names, 2)}
    selected = max(pairs, key=pairs.get).split("与")

    def estimate(x, y, dx, dy):
        groups = [color_groups(at(patches[17][k], x,y)) for k in selected]
        common = sorted(set(groups[0]) & set(groups[1]))
        if not common:
            raise ValueError("No shared RGB colors")
        counts = [sum(len(g[t]) for t in common) for g in groups]
        rows = []
        for t in common:
            row = [*t]
            for g in groups:
                row.append(len(g[t]))
            for n in (16,18):
                for name,g in zip(selected,groups):
                    end = at(patches[n][name], x+dx, y+dy).reshape(-1,3)[g[t]]
                    row += [np.median(yprime(end) - yprime(np.array(t))),
                            np.median(np.ptp(end,axis=1) - np.ptp(t))]
            rows.append(row)
        data = np.asarray(rows)
        gaps = np.column_stack((data[:,5:7]-data[:,7:9],data[:,9:11]-data[:,11:13]))
        changes = list(np.median(gaps, axis=0))
        return [len(common), *counts, *[rounded(m) for m in changes]], data

    def limits(shared):
        shifts = [-3,0,3] if shared else [-1,0,1]
        vals = [estimate(x,y,0,0)[0] if shared else estimate(0,0,x,y)[0]
                for x,y in product(shifts,repeat=2)]
        return [[min(v),max(v)] for v in zip(*vals)]

    ref, data = estimate(0,0,0,0)
    return {"共同颜色种数": pairs, "比较顺序": selected,
            "汇总列": "共同颜色种数、两框点数、按每种同色等权取两框变化之差的中位数（图16减17的ΔY′、ΔC，图18减17的ΔY′、ΔC），均为前框减后框。",
            "原位": ref, "共同移框": limits(True), "仅移动图16或18": limits(False),
            "同色明细列": "起始R、G、B、两框点数，其后为同色点变化的中位数（图16减17的前框ΔY′、ΔC、后框ΔY′、ΔC，然后图18减17按同序）。",
            "同色明细":[[int(v) for v in row[:5]]+[rounded(v) for v in row[5:]] for row in data]}


def slider(rgb, dy):
    out = []
    for y in (588, 635, 680):
        white = np.flatnonzero(rgb[y+dy, 78:307].min(axis=1) > 242) + 78
        groups = np.split(white, np.flatnonzero(np.diff(white)>1)+1)
        longest = max(groups, key=len)
        if not 8 <= len(longest) <= 20:
            raise ValueError("No reliable white marker")
        out.append([int(longest[0]), int(longest[-1])])
    return out


def main():
    patches, landmarks, tabs = {}, {}, {}
    for f in SOURCES["figures"]:
        n, dy = f["figure"], f["dy"]
        raw = read(f)
        patches[n] = {k:region(raw, v, dy) for k, v in SOURCES["boxes"].items()}
        landmarks[n] = {k:region(raw, v, dy) for k, v in SOURCES["anchors"].items()}
        if n != 16:
            tabs[n] = slider(raw, dy)
        del raw
    out = {
        "定位列": "以17为基准扣除dy，最佳水平、垂直偏移及最高、次高亮度梯度余弦",
        "定位": {n:{k:register(landmarks[17][k], v) for k, v in landmarks[n].items()}
               for n in (16, 18)},
        "滑块": "依次为色相、饱和度、明度。中心横线最长白段的起止横坐标，含两端。",
        "白段": tabs,
        "单图列": "Y′、C、R、G、B中位数，C≥24的有符号色相角中位数、有效点百分比、R≥250百分比",
        "差值列": "逐点ΔY′、ΔC、ΔR、ΔG、ΔB中位数，两图C≥24的最短色相角差中位数、有效点百分比、C阈值改为16和40的角差中位数、Y′升高和C升高点百分比",
        "移框列": "依次为ΔY′、ΔC、色相角差的中位数范围。共同移框±3，错位只移后图±1，各含原位和八个邻位。",
        "起始重叠说明": "仅图17，按Y′分组。依次为下方翻边、右上平纸。距离取RGB各通道绝对差的最大值。minimum为跨框最小距离，example为一对最近颜色，commonRGB为共同颜色种数。shift为共同移动±3的范围。每组nearestMedian按像素计，covered依次为能在另一框找到距离≤0、1、3、5、10的点数，可复用对照点。",
        "起始重叠": overlap_check(patches[17]),
        "纸面同色核对": common_colors(patches),
        "亮度分组列": "以图17的Y′分组，点数、起始Y′中位、逐点ΔY′/C/R/G/B/色相角中位、ΔR/G/B对ΔY′的加权均值贡献、ΔY′均值。附两图共同移框±3时的范围，角差取两图C≥24。",
        "亮度分组": {k:same_light(patches[17][k], patches[18][k])
                  for k in ("下方翻边", "右上平纸")},
        "分区": {}}
    for key, (x, y, x2, y2) in SOURCES["boxes"].items():
        out["分区"][key] = row = {"点数": (x2-x)*(y2-y)}
        for n in (16, 17, 18):
            row[n] = stats(patches[n][key])
        for n, m in [(16, 17), (17, 18)]:
            a, b = patches[n][key], patches[m][key]
            row[f"{n}→{m}"] = {
                "差值": delta(at(a), at(b)), "移框": moves(a, b, True),
                "错位": moves(a, b, False)}
    print(json.dumps(out, separators=(",", ":"), ensure_ascii=False, allow_nan=False))


if __name__ == "__main__":
    main()
