"""Post-hoc test. Does a high percentile still refer to the same material?"""
import argparse
import json
from pathlib import Path

import numpy as np
from flash import OLD, ORDER, ROW, TRANSFORMS, old, fmt, bounded

HERE = Path(__file__).resolve().parent
PATCHES = {
    "花瓣上层":[93,95,123,117],
    "花瓣下层":[99,144,122,163],
    "花枝间的亮隙":[94,193,118,216],
    "右侧花瓣框外对照":[203,121,224,152],
}
Q = (85, 90, 92.5, 95, 97.5, 99)


def sample(images, box):
    values=[]
    for n in ORDER:
        lum = old.luma(images['flash', n])
        yy,xx = old.indices(lum.shape, TRANSFORMS[n], box)
        y,x = np.rint(yy).astype(int), np.rint(xx).astype(int)
        values.append([lum[np.ix_(y+v,x+u)] for v,u in old.OFFSETS])
    return np.array(values)


def nearby(mask):
    pad = np.pad(mask, 2)
    h,w = mask.shape
    return np.logical_or.reduce([pad[j:j+h, i:i+w] for i in range(5) for j in range(5)])


def describe(images, key):
    box = ROW['regions'][key]['box']
    values = sample(images, box)
    ranked = np.percentile(values, Q, axis=(-2,-1)).transpose(1,2,0)
    bounds = bounded(ranked)
    higher = ranked[:,4,list(Q).index(95)]
    masks = values[:,4] >= higher[:,None,None]
    items = []
    for i in (0,3):
        original = masks[i]
        counts = []
        for other in masks:
            counts.append([int((other & original).sum()), int((original & nearby(other)).sum())])
        fixed = np.median(values[:,:,original], axis=2)
        ys, xs = np.where(original)
        inside = dict()
        if key=='兰花':
            for name,(l,t,r,b) in PATCHES.items():
                within = (xs+box[0]>=l)&(xs+box[0]<r)&(ys+box[1]>=t)&(ys+box[1]<b)
                inside[name] = int(within.sum())
        items.append({"anchor":ORDER[i],"count":int(original.sum()),
                      "sameOrNear":counts,"fixedMedian":fmt(fixed[:,4]),
                      "fixedLow":fmt(fixed.min(1)),"fixedHigh":fmt(fixed.max(1)),
                      "fixedInPatch":inside})
    return {"box":box,"rank":{k:fmt(v) for k,v in bounds.items()},
            "mask95":items}


def run(paths):
    src=next(t for t in json.loads((OLD/'evidence.json').read_text(encoding='utf-8'))['sources']
             if t['id']=='flash')
    images = old.read_images(paths, {('flash',x['order']):x for x in src['files'] if x['order'] in ORDER})
    data = {"order":ORDER,"percentiles":Q, "series":{n:describe(images,n) for n in ROW['regions']},
            "patches":{}}
    for k,box in PATCHES.items():
        v=sample(images,box)
        val=np.median(v,axis=(-2,-1))
        data["patches"][k]={"box":box,"centre":fmt(val[:,4]),"low":fmt(val.min(axis=1)),
                             "high":fmt(val.max(axis=1))}
    return data


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('files',type=Path,nargs='+')
    parser.add_argument('--check',action='store_true')
    opts=parser.parse_args()
    doc=json.dumps(run(opts.files),ensure_ascii=False,allow_nan=False,separators=(',',':'))
    if opts.check:
        if json.loads((HERE/'highlights.json').read_text(encoding='utf-8'))!=json.loads(doc):
            raise ValueError("Different quantile or spatial mask results")
        print("亮端分位和固定位置两种取样复核一致。")
    else:
        print(doc)
