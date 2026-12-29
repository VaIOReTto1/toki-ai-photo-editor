"""Recheck the same red-dominant pixels across the 0, -91 and +100 previews."""
from pathlib import Path
import argparse
import hashlib
import json

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
POLY = [(222,716),(297,640),(365,597),(489,605),(617,565),(736,536),
        (782,576),(795,688),(811,802),(766,906),(586,907),(286,847),(218,802)]
SHIFT = [(0,0)] + [(x,y) for x in (-1,0,1) for y in (-1,0,1) if x or y]
COEFF = np.array([.2126,.7152,.0722])


def points(arrows):
    y,x = np.mgrid[530:914,214:818]
    ok = np.zeros(x.shape, bool)
    for (u,v),(p,q) in zip(POLY,POLY[1:]+POLY[:1]):
        if v==q:
            continue
        ok ^= ((y>v)!=(y>q)) & (x < u+(p-u)*(y-v)/(q-v))
    y,x = y[ok],x[ok]
    dist = []
    for a,b,c,d in arrows:
        dx,dy=c-a,d-b
        t=np.clip(((x-a)*dx+(y-b)*dy)/(dx*dx+dy*dy),0,1)
        dist.append(np.hypot(x-a-t*dx,y-b-t*dy))
    return y,x,np.min(dist,axis=0)


def changes(base, target):
    y = base@COEFF
    v = target@COEFF
    diff = v-y
    # The three values are for the original position, worst and best of 9.
    def limits(a):
        return np.array([a[0],a.min(),a.max()]).round(4).tolist()
    hits = 100*(target[...,0]>=250).mean(1)
    thresholds = {str(level):limits(100*(target[...,0]>=level).mean(1)-
                        100*(base[:,0]>=level).mean()) for level in (245,250,253,255)}
    return dict(deltaY=limits(diff.mean(1)),redDeltaByThreshold=thresholds,
                redPct=limits(hits), redDelta=limits(hits-100*(base[:,0]>=250).mean()),
                whitePct=limits(100*(target.min(-1)>=250).mean(1)),
                meanRGB=target[0].mean(0).round(3).tolist())


def review(folder):
    src=json.loads((HERE/'sources.json').read_text(encoding='utf-8'))
    meta={r['figure']:r for r in src['figures']}
    y,x,dist=points([meta[i]['arrow'] for i in (5,6,7)])
    data={}
    for n in (5,6,7):
        path=folder/f'rose-{n}.jpg'
        assert hashlib.sha256(path.read_bytes()).hexdigest()==meta[n]['sha256']
        with Image.open(path) as img:
            assert img.mode=='RGB' and list(img.size)==meta[n]['size'] and meta[n]['dy']==0
            rgb=np.asarray(img)
        data[n]=np.stack([rgb[y+dy,x+dx] for dx,dy in SHIFT]).astype(np.int16)
    base=data[5][0]
    red=(base[:,0]-base[:,1]>=40)&(base[:,0]-base[:,2]>=30)
    Y=base@COEFF
    rows=[]
    for guard in (40,26,56):
        for shift in (0,-10,10):
            lo,hi=55+shift,115+shift
            bands=[]
            for b in [Y<lo,(Y>=lo)&(Y<hi),Y>=hi]:
                keep=b&red&(dist>=guard)
                a=base[keep]
                assert len(a)>=1000
                bands.append(dict(n=len(a),meanY=round(float(Y[keep].mean()),4),
                                  meanRGB=a.mean(0).round(3).tolist(),
                                  redPct=round(float((a[:,0]>=250).mean())*100,4),
                                  minus=changes(a,data[6][:,keep]),plus=changes(a,data[7][:,keep])))
            dark,mid,light=bands
            # Check independent extremes across bands, deliberately conservative.
            darker=light['minus']['deltaY'][2]<dark['minus']['deltaY'][1]
            lighter=dark['plus']['deltaY'][1]>light['plus']['deltaY'][2]
            redOnly=[b['plus']['redDelta'][1]>20 and b['plus']['whitePct'][2]<1 for b in bands]
            rows.append(dict(clearance=guard,edges=[lo,hi],bands=bands,
                             strongerFallInLight=darker,strongerRiseInDark=lighter,hit=redOnly))
    return dict(polygon=POLY,rows=rows)


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('folder',type=Path)
    cli.add_argument('--check',action='store_true')
    args=cli.parse_args()
    report=json.dumps(review(args.folder),ensure_ascii=False,separators=(',',':'))
    if args.check:
        if json.loads(report)!=json.loads((HERE/'bands.json').read_text(encoding='utf-8')):
            raise ValueError('Rose-band measurements changed')
        print('Rose bands match.')
    else:
        print(report)
