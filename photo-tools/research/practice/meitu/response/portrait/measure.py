#!/usr/bin/env python3
"""Re-read published Meitu illustrations. No network or image output."""
import argparse
import hashlib
import json
from pathlib import Path
import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
Y = np.asarray([.2126, .7152, .0722])


def read(spec, root):
    raw = {}
    left = {v["sha256"]: k for k, v in spec["files"].items()}
    for p in root.iterdir():
        if not p.is_file() or p.stat().st_size > 4000000:
            continue
        digest = hashlib.sha256(p.read_bytes()).hexdigest()
        if digest not in left:
            continue
        k = left.pop(digest)
        with Image.open(p) as im:
            assert list(im.size) == spec["files"][k]["size"]
            raw[k] = np.asarray(im.convert("RGB"), dtype=float)
        if not left:
            break
    if left:
        raise ValueError("Missing original illustration(s): " + str(list(left.values())))
    return raw


def window(a, rect, dx=0, dy=0):
    x, y, w, h = rect
    b = a[y+dy:y+dy+h, x+dx:x+dx+w]
    if b.shape[:2] != (h, w) or min(x+dx, y+dy) < 0:
        raise ValueError("Out of bounds")
    return b


def projection(t):
    x,y,w,h=t["within"]
    return x+w*.5,y+h*.5


def anchors(a, rect, initial, offset):
    x, y, w, h = rect
    u, v = x+w*.5, y+h*.5
    dx, dy, sx, sy = offset
    tx, ty = initial[1:]
    m, n = np.meshgrid(np.arange(x, x+w, 4), np.arange(y,y+h,4))
    xx, yy = tx+m+dx+(m-u)*sx, ty+n+dy+(n-v)*sy
    ix, iy = np.floor(xx).astype(int), np.floor(yy).astype(int)
    if ix.min()<0 or iy.min()<0 or ix.max()+1>=a.shape[1] or iy.max()+1>=a.shape[0]:
        raise ValueError("Alignment outside frame")
    f, g = xx-ix, yy-iy
    z = ((1-f)*(1-g)*a[iy,ix] + f*(1-g)*a[iy,ix+1]
         + (1-f)*g*a[iy+1,ix] + f*g*a[iy+1,ix+1])
    return z.ravel()


def fit(raw, t, refit):
    (ia, _, _), (ib, _, _) = t["panels"]
    def features(rgb):
        y = rgb@Y
        return [np.roll(y, -3, axis=j)-np.roll(y, 3, axis=j) for j in (0, 1)]
    def sample(g, i, p):
        v = np.concatenate([anchors(a,t["within"],t["panels"][i],p) for a in g])
        return v / np.sqrt(np.sum(v*v))
    g1, g2 = features(raw[ia]), features(raw[ib])
    ref = sample(g1, 0, [0, 0, 0, 0])
    def score(p):
        return np.sum(ref * sample(g2,1,p))
    if refit:
        from scipy.optimize import minimize
        fit = minimize(lambda p:-score(p), [0.,0.,0.,0.],method="Powell",
                       bounds=[(-2,2),(-2,2),(-.008,.008),(-.008,.008)],
                       options=dict(xtol=1e-5,ftol=1e-7))
        return fit.x.round(7).tolist()
    u, v, sx, sy = t["offset"]
    ranks = []
    for dy in range(-2, 3):
        for dx in range(-2, 3):
            ranks.append([round(float(score([u+dx,v+dy,sx,sy])), 5), dx, dy])
    return sorted(ranks, reverse=True)[:3]


def project_centre(trial, box):
    x, y, w, h = box
    u, v = projection(trial)
    dx, dy, sx, sy = trial["offset"]
    return round(dx+(x+.5*w-u)*sx), round(dy+(y+.5*h-v)*sy)


def metrics(im, rect, x, y):
    v = window(im, rect, x, y)
    l = v @ Y
    measures = [l.mean(), np.ptp(v, axis=2).mean()]
    for s in [1, 6]:
        dx = np.abs(l[:, s:] - l[:, :-s]).mean()
        dy = np.abs(l[s:, :] - l[:-s, :]).mean()
        measures.append(.5*(dx + dy))
    measures.extend(v.mean(axis=(0, 1)))
    return np.asarray(measures)


def analyze(spec, raw):
    result = {}
    for t in spec["trials"]:
        ranks = fit(raw, t, False)
        if ranks[0][1:] != [0, 0] or ranks[0][0] < .8 or ranks[0][0] <= ranks[1][0]:
            raise ValueError(t["id"] + ": recheck the offsets " + str(ranks))
        rows = {}
        for name, rect in t["patches"].items():
            bins = []
            for j, (k, x, y) in enumerate(t["panels"]):
                if j:
                    ux, uy = project_centre(t, rect)
                    x, y = x+ux, y+uy
                bins.append(np.stack([metrics(raw[k], rect, x+dx, y+dy)
                                      for dy in (-1, 0, 1) for dx in (-1, 0, 1)]))
            a, b = bins
            d = b[4] - a[4]
            # Deliberately allow the two locations to wander separately.
            metrics_arr = np.stack((a[4], b[4], d, b.min(0)-a.max(0), b.max(0)-a.min(0)))
            rows[name] = metrics_arr.round(3).tolist()
        result[t["id"]] = {"alignment": ranks, "regions": rows}
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("root", type=Path, help="local directory of public tutorial files")
    p.add_argument("--check", action="store_true")
    p.add_argument("--refit", action="store_true", help="audit original alignment coefficients (SciPy)")
    args = p.parse_args()
    sources = json.loads((HERE / "sources.json").read_text(encoding="utf-8"))
    images = read(sources, args.root)
    if args.refit:
        for t in sources["trials"]:
            v = np.asarray(fit(images, t, True))
            diff = np.abs(v - t["offset"])
            if np.any(diff > [.05,.05,.0002,.0002]):
                raise ValueError(t["id"] + ": recheck affine fit")
    out = analyze(sources, images)
    if args.check:
        expected = json.loads((HERE / "observed.json").read_text(encoding="utf-8"))
        assert out == expected, "Different reader, record, or source"
        print(len(out), "comparisons match")
    else:
        print(json.dumps(out, ensure_ascii=False, separators=(",", ":")))


if __name__ == "__main__":
    main()
