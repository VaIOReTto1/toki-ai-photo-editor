"""Hold out Flash 80. Reuse the public source hashes and placement of the prior study."""
import argparse
import json
from pathlib import Path
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
OLD = HERE.parents[1] / 'response' / 'lighting'
sys.path.insert(0, str(OLD))
import measure as old

PRE = json.loads((OLD / "regions.json").read_text(encoding="utf-8"))
SPEC = PRE['flashTiles']
ORDER = SPEC['sourceOrder']
assert ORDER == [8, 4, 5, 9]
ROW = next(rec for rec in PRE["measurements"] if rec["id"]=="flash")
TRANSFORMS = {n:ROW['register'][ROW['order'].index(n)] for n in ORDER}
METRICS = ['medianY', 'q95Y', 'p90-p10', 'highAny', 'highAll']


def bounded(stack):
    """All offsets independent; both 80 displays must clear a common limit."""
    a, b, c, d = np.asarray(stack, dtype=float)
    av80 = .5*(b[4]+c[4])
    predicted = (4*a[4]+7*d[4])/11
    lo = np.minimum(b.min(0), c.min(0))-(4*a.max(0)+7*d.max(0))/11
    hi = np.maximum(b.max(0), c.max(0))-(4*a.min(0)+7*d.min(0))/11
    diff80 = abs(b[4]-c[4])
    extra = np.maximum(0.,np.maximum(lo, -hi)-diff80)
    distance = np.maximum(0.,np.maximum(d.min(0)-a.max(0), a.min(0)-d.max(0)))
    return { 'point': np.stack([a[4], b[4], c[4], d[4]]),
             'prediction':predicted, 'error':av80-predicted, 'lo':lo, 'hi':hi,
             'extra':extra,'distance':distance, 'nearest':av80-d[4], 'diff80':diff80 }


def fmt(x):
    return np.round(x.astype(float), 4).tolist()


def tile_stats(raw, size, half_shift=False):
    x0, y0, x1, y1 = SPEC['region']
    if half_shift:
        x0, y0 = x0+size//2, y0+size//2
        x1, y1 = x1-size//2, y1-size//2
    box = [x0,y0,x1,y1]
    entries = []
    for n in ORDER:
        photo = old.luma(raw["flash", n])
        yy, xx = old.indices(photo.shape, TRANSFORMS[n], box)
        y, x = np.rint(yy).astype(int), np.rint(xx).astype(int)
        shape = (len(y)//size, size, len(x)//size, size)
        entries.append([np.median(photo[np.ix_(y+v, x+u)].reshape(shape), axis=(1,3))
                        .ravel() for v,u in old.OFFSETS])
    stack = np.stack(entries)
    r = bounded(stack)
    stats = dict(box=box,size=size)
    if size == 32 and not half_shift:
        assert stack.shape == (4,9,520)
        assert [old.counts(stack, t)for t in SPEC['thresholds']]==SPEC["shifted"]
    for key, mask in (("all",r["distance"]>=0), ("endsOver10",r["distance"]>10)):
        ae = abs(r['error'][mask])
        nearest_error = abs(r['nearest'][mask])
        def qa(seq):
            return fmt(np.percentile(seq, [50,90,95,100]))
        stats[key] = {'n':len(ae), 'absError':qa(ae), 'near100':qa(nearest_error),
                      'better':int(np.sum(ae < nearest_error)),
                      'same80':qa(r['diff80'][mask]),
                      'clears':[int(np.sum(r["extra"][mask]>v)) for v in (0,1,3,5)],
                      'above':int(np.sum((r['lo']-r['diff80'])[mask]>1)),
                      'below':int(np.sum((-r['hi']-r['diff80'])[mask]>1))}
    stats['examples'] = []
    for j in np.argsort(-r["extra"])[:3]:
        i, k = divmod(int(j), shape[2])
        stats['examples'].append({'xy':[x0+size*k, y0+size*i],
                                 **{q:fmt(np.asarray(t[...,j])) for q,t in r.items()}})
    return stats


def check_box(raw, region):
    readings = []
    for n in ORDER:
        frame = raw["flash",n]
        y, x = old.indices(frame.shape[:2], TRANSFORMS[n], region['box'])
        samples = []
        for v,u in old.OFFSETS:
            p = frame[np.ix_(np.rint(y+v).astype(int),np.rint(x+u).astype(int))]
            lum = old.luma(p)
            q10,q50,q90,q95 = np.percentile(lum,[10,50,90,95])
            samples.append([np.median(lum), q95, q90-q10, 100*np.mean(p.max(axis=2)>=250),
                            100*np.mean(p.min(axis=2)>=250)])
        readings.append(samples)
    arr = np.asarray(readings)
    r = bounded(arr)
    for m in ('medianY', 'q95Y','highAny'):
        assert np.max(abs(r['point'][:,METRICS.index(m)]-np.array(region[m])[1:5]))<.0052
    return {k:fmt(t) for k,t in r.items()}


def measurements(paths):
    doc = json.loads((OLD / 'evidence.json').read_text(encoding='utf-8'))
    src = next(x for x in doc['sources'] if x['id']=='flash')
    needed = {('flash',v['order']):v for v in src['files'] if v['order'] in ORDER}
    raw = old.read_images(paths, needed)
    return {'source':src['url'], 'order':ORDER, 'settings':[45,80,80,100],
            'metrics':METRICS, 'regions':{k:check_box(raw,v) for k,v in ROW["regions"].items()},
            'quartet':[50,90,95,100], 'margins':[0,1,3,5],
            'grids':[tile_stats(raw,z,m) for z,m in [(32,False),(16,False),(64,False),(32,True)]]}


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('files',type=Path,nargs='+')
    parser.add_argument('--check',action='store_true')
    opts=parser.parse_args()
    data=measurements(opts.files)
    if opts.check:
        if json.loads((HERE/'flash.json').read_text(encoding='utf-8'))!=data:
            raise ValueError("Different Flash 80 interpolation statistics")
        print("四幅官方截图、八处实物和四种网格的中间档估计复核一致。")
    else:
        print(json.dumps(data,ensure_ascii=False,allow_nan=False,separators=(',',':')))
