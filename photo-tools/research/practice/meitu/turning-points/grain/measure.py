"""Native-grid checks on two pairs of published stills, no network or outputs of images."""
from pathlib import Path
import sys
import argparse
import json
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "light-scenes"))
from review_sources import get_frame, match, tools
sys.path.insert(0, str(HERE.parents[1] / "light-scenes" / "video"))
from measure_texture import features, SHIFTS, rounded, FIELDS

SRC = json.loads((HERE / "sources.json").read_text(encoding="utf-8"))
EDGE = ["meanA","meanB","rmsA","rmsB","align","gain","resid","nFlat","nEdge",
        "flatA","flatB","edgeA","edgeB","edgeSame","edgeAlong"]
THRESH = [(1, 12), (.5, 8), (2, 20)]


def changes(a, gap):
    return np.concatenate([(a[:, gap:]-a[:, :-gap]).ravel(),
                           (a[gap:, :]-a[:-gap, :]).ravel()])


def edge(y0, y1, gap=1, band=THRESH[0]):
    a, b = changes(y0, gap), changes(y1, gap)
    ab = abs(a)
    rms_a, rms_b = np.sqrt(np.mean(a*a)), np.sqrt(np.mean(b*b))
    gain = np.mean(a*b) / (rms_a*rms_a)
    align = np.mean(a*b)/(rms_a*rms_b)
    residual = np.sqrt(np.mean((b-gain*a)**2))
    flat, strong = ab <= band[0], ab >= band[1]
    f0 = np.mean(ab[flat]) if flat.any() else None
    f1 = np.mean(abs(b[flat])) if flat.any() else None
    order = np.sign(a[strong])*b[strong]
    stats = [np.mean(ab[strong]),np.mean(abs(b[strong])),
             100*np.mean(order>0),np.mean(order)] if strong.any() else [None]*4
    return [np.mean(ab),np.mean(abs(b)),rms_a,rms_b,align,gain,residual,
            flat.sum(),strong.sum(),f0,f1,*stats]


def as_array(seq):
    return [None if x is None else int(x) if isinstance(x, (int, np.integer))
            else round(float(x), 4) for x in seq]


def intervals(samples):
    # For bands with no pairs in one variant, deliberately omit the range.
    valid = [all(q is not None for q in v) for v in zip(*samples)]
    return {key:as_array([fn(v) if ok else None
                         for v,ok in zip(zip(*samples), valid)])
            for key,fn in (("low",min),("high",max))}


def subvalues(y0, y1, bounds, offsets, gap):
    x,y,r,b = bounds
    return [edge(y0[y+j:b+j,x+i:r+i],y1[y+v:b+v,x+u:r+u],gap)
            for (i,j),(u,v) in offsets]


def stats(a, b, y0, y1, bounds):
    x,y,r,z = bounds
    box = (x,y,r-x,z-y)
    result = {}
    for label, frame in (('before',a),('after',b)):
        m = features(frame, box)
        result[label] = [rounded(m[0]),rounded(m.min(axis=0)),rounded(m.max(axis=0))]
    for gap in (1,6):
        base = subvalues(y0, y1, bounds, [(d,d) for d in SHIFTS], gap)
        value = as_array(base[0])
        assert abs(value[0]-result["before"][0][2 if gap==1 else 3])<.00015
        assert abs(value[1]-result["after"][0][2 if gap==1 else 3])<.00015
        result[str(gap)] = {"values":value,**intervals(base)}
    return result


def compare(folder, case):
    a, b = [get_frame(folder, SRC['frames'][str(n)]) for n in case['fig']]
    anchors = match([a,b], case['anchors'])
    if a.shape != b.shape:
        raise ValueError("Mismatched dimensions")
    y0, y1 = a @ tools.WEIGHTS, b @ tools.WEIGHTS
    bounds = case["centre"]
    x,y,r,c = bounds
    ref = y0[y:c,x:r]
    alt = y1[y:c,x:r]
    allpixels = {}
    for gap in (1,6):
        by_offset = subvalues(y0, y1, bounds, [((0,0),d) for d in SHIFTS], gap)
        allpixels[str(gap)] = {"bands":[as_array(edge(ref, alt, gap, p)) for p in THRESH],
                               "offsets":[as_array(e) for e in by_offset]}
    return {"anchors":anchors, "centre":allpixels,
            "regions":{n:stats(a,b,y0,y1,v) for n,v in case["regions"].items()}}


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('directory', type=Path)
    ap.add_argument('--check', action='store_true')
    args = ap.parse_args()
    data = {"fields":FIELDS,"edge":EDGE,"thresholds":THRESH,"offsets":SHIFTS,
            "cases":{k:compare(args.directory,case) for k,case in SRC["cases"].items()}}
    output = json.dumps(data, ensure_ascii=False, separators=(',', ':'), allow_nan=False)
    if args.check:
        saved = json.loads((HERE / 'readings.json').read_text(encoding="utf-8"))
        if json.loads(output)!=saved:
            raise ValueError("Still data changed")
        print("同图、邻点与间隔六像素复测一致。")
    else:
        print(output)


if __name__=="__main__":
    main()
