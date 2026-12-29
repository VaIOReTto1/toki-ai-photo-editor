"""Subsample landmarks and measure published frames. No network or photo exports."""
import argparse
import json
from pathlib import Path
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from landmarks import align
sys.path.insert(0, str(HERE.parents[1] / "light-scenes"))
from review_sources import get_frame
sys.path.insert(0, str(HERE.parents[1] / "light-scenes" / "video"))
from measure_texture import features, SHIFTS, rounded, FIELDS

SRC = json.loads((HERE / "sources.json").read_text(encoding="utf-8"))
CENTER = np.array([386.5, 516.])
WEIGHTS = np.array([.2126, .7152, .0722])
GEOMETRY = np.array([773., 1032.])


def fit(reference, other, which):
    x, y, r, b = SRC["visible"][which]
    scale = (r-x)/GEOMETRY[0]
    start = [scale, scale, (x+r)/2, (y+b)/2]
    zero = [1, 1, CENTER[0], CENTER[1]+134]
    return align(reference, other, dict(SRC, center=CENTER), zero, start,
                 [.025, .025, 12, 12], which in {"10", "11", "12"})


def decode(folder):
    baseline = get_frame(folder, SRC['frames']['11']) @ WEIGHTS
    for fig, info in SRC["frames"].items():
        rgb = get_frame(folder, info)
        position = fit(baseline, rgb @ WEIGHTS, fig)
        yield fig, rgb, position


def weights(edges):
    x0, x1 = int(np.floor(edges[0])), int(np.ceil(edges[-1]))
    pix = np.arange(x0, x1)[None, :]
    ws = (np.minimum(edges[1:, None], pix+1) -
          np.maximum(edges[:-1, None], pix)).clip(0)
    ws /= np.diff(edges)[:, None]
    assert np.max(abs(ws.sum(1)-1)) < 1e-8
    return slice(x0, x1), ws


def mean_diff(values, gap):
    # Columns and rows are adjacent cell averages, not interpolated pixels.
    dx = np.abs(values[:, gap:]-values[:, :-gap])
    dy = np.abs(values[gap:, :]-values[:-gap, :])
    return (dx.sum()+dy.sum()) / (dx.size+dy.size)


def blocks(frame, box, t, unit):
    # The same physical coordinates in photo 11, measured on several grids.
    # Integrals of native pixel values weighted by fractional area.
    x0, y0, x1, y1 = box
    def grid(l, r):
        n = (r-l)//unit
        assert n >= 2
        return (l+r)/2 + unit*(np.arange(n+1)-n/2)
    sx, sy, cx, cy = t
    gridx = (grid(x0, x1)-CENTER[0])*sx+cx
    gridy = (grid(y0, y1)-CENTER[1])*sy+cy
    result = []
    for dx, dy in SHIFTS:
        xs, wx = weights(gridx+dx)
        ys, wy = weights(gridy+dy)
        values = wy @ frame[ys, xs] @ wx.T
        p10, p90 = np.percentile(values, [10, 90])
        row = [p90-p10, mean_diff(values, 1)]
        if unit == 2:
            row.append(mean_diff(values, 3))
        result.append(row)
    return np.asarray(result)


def native(box, t):
    a = np.rint((np.array(box).reshape(2,2)-CENTER)*t[:2]+t[2:]).astype(int)
    return [*a[0], *(a[1]-a[0])]


def compare(rgb, t):
    y = rgb @ WEIGHTS
    out = {}
    for label, rect in SRC['regions'].items():
        x,y0,w,h = native(rect, t)
        q = np.column_stack([features(rgb, (x,y0,w,h))] +
                            [blocks(y, rect, t, u) for u in (2, 4, 8)])
        out[label] = {'native': [int(x),int(y0),int(w),int(h)],
                      'middle':rounded(q[0]), 'low':rounded(q.min(axis=0)),
                      'high':rounded(q.max(axis=0))}
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('directory', type=Path)
    ap.add_argument('--check', action='store_true')
    opts = ap.parse_args()
    fields = FIELDS + ['span2','diff2','diff2at6','span4','diff4','span8','diff8']
    data = {'fields':fields, 'frames':{}}
    for key, rgb, position in decode(opts.directory):
        if min(position['test'])<.80 or np.max(abs(np.array(position['testNudge'])))>1:
            raise ValueError(f"{key} needs new landmarks")
        data['frames'][key] = {**position, 'regions':compare(rgb, position['transform'])}
    if opts.check:
        stored = json.loads((HERE / 'readings.json').read_text(encoding="utf-8"))
        def verify(a, b):
            if isinstance(a, dict):
                assert a.keys()==b.keys()
                for key in a:
                    verify(a[key], b[key])
            elif isinstance(a, list):
                assert len(a)==len(b)
                for x, y in zip(a, b):
                    verify(x, y)
            elif isinstance(a, float):
                assert abs(a-b)<.00021
            else:
                assert a==b
        verify(data, stored)
        print('婚纱样片的文件、定位和分区结果复核一致。')
    else:
        print(json.dumps(data, ensure_ascii=False, separators=(',', ':')))


if __name__ == "__main__":
    main()
