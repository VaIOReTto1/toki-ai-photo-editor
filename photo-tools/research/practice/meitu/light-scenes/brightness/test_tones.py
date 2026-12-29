"""Check two expectations on the four published desk screenshots."""
import argparse
import json
from pathlib import Path
import sys

import numpy as np
from scipy.ndimage import minimum_filter, maximum_filter

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from review_sources import get_frame, read, match, tools
sys.path.insert(0,str(HERE.parent/'japan'))
from trace import per_box, FIELDS

BANDS = [(25,65), (95,165), (225,245)]
OFFSETS=[(0,0)]+[(x,y) for y in (-1,0,1) for x in (-1,0,1) if x or y]


def rect(image, bounds, shift=(0,0)):
    x,y,r,b = bounds
    dx,dy = shift
    return image[y+dy:b+dy,x+dx:r+dx]


def diagnostics(a,b,win):
    x,y,r,h=win
    first,second=rect(a,win),rect(b,win)
    diff = np.abs(first.astype(int)-second)
    return dict(samples=diff.shape[0]*diff.shape[1],
                unchanged=int(np.all(diff==0,axis=2).sum()),
                rms=round(float(np.mean(diff**2)**.5),4),
                meanAbs=round(float(diff.mean()),4))


def trial(a,b,window,smooth=False):
    """Use reference colors to select bands. Recompute all masks after shifts."""
    lum=[im @ tools.WEIGHTS for im in (a,b)]
    keep = np.ones(lum[0].shape,dtype=bool)
    if smooth:
        keep = (maximum_filter(lum[0],size=5) - minimum_filter(lum[0],size=5)) <= 12
    losses,counts=[],[]
    for offset in OFFSETS:
        start=rect(lum[0],window,offset)
        base=rect(keep,window,offset)
        mask=[base & (start>=minv) & (start<=maxv) for minv,maxv in BANDS]
        counts.append([int(m.sum()) for m in mask])
        for other in OFFSETS:
            dy=start-rect(lum[1],window,other)
            losses.append([float(dy[m].mean()) if m.any() else None for m in mask])
    counts=np.asarray(counts)
    def summary(data):
        return [round(float(n),4) for n in (data[0],min(data),max(data))]
    valid=[bool(k>=500) for k in counts.min(axis=0)]
    out=[]
    for i,band in enumerate(BANDS):
        values=[v[i] for v in losses]
        out.append(dict(band=band,n=counts[0,i].item(),minimum=int(counts[:,i].min()),
                        enough=valid[i],drop=summary(values) if None not in values else None))
    checks=[]
    for target in (0,2):
        ok=valid[1] and valid[target]
        s=summary([v[1]-v[target] for v in losses]) if ok else None
        checks.append(dict(comparedTo=BANDS[target],gap=s,holds=s[1]>0 if ok else None))
    return dict(bands=out,comparisons=checks)


def analyze(folder):
    cfg=read('brightness','areas')
    imgs={}
    for k,r in read('brightness','sources')['frames'].items():
        x,y=r['origin']
        imgs[k]=get_frame(folder,r)[y:y+492,x:x+739]
    w=cfg['window']
    # A tutorial arrow in the lower margin of D4 comes very close to the edge.
    # Keep the original boxes for the test and exclude the last rows separately.
    safe=[*w[:3],468]
    result=dict(fields=FIELDS,anchors={},comparisons={},areas={})
    for key,img in imgs.items():
        if key!='A4':
            result['anchors'][key]=match([imgs['A4'],img],cfg['landmarks'])
        result['areas'][key]={name:per_box(img,box) for name,box in cfg['regions'].items()}
    for p,q in (('D3','A4'),('D4','D5')):
        result['comparisons'][p+q]=[diagnostics(imgs[p],imgs[q],win) for win in (w,safe)]
    result['tests']={}
    for p,q in (('A4','D4'),('D3','D4')):
        key=p+q
        a,b=imgs[p],imgs[q]
        area=result['areas']
        changes={}
        for name in ['右上白桌','黑白键盘']:
            v,w2=area[p][name],area[q][name]
            changes[name]=[round(w2[after][1]-v[before][1],4) for before,after
                           in [('middle','middle'),('high','low'),('low','high')]]
        result['tests'][key]=dict(initial=trial(a,b,w),trim=trial(a,b,safe),
               flat=trial(a,b,safe,True),spreadDelta=changes)
    return result


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder',type=Path)
    parser.add_argument('--check',action='store_true')
    args=parser.parse_args()
    data=analyze(args.folder)
    # Tuples in memory are represented as arrays in JSON.
    s=json.dumps(data,ensure_ascii=False,separators=(',',':'),allow_nan=False)
    if args.check:
        if json.loads(s)!=read('brightness','readings'):
            raise ValueError('Desk reading mismatch')
        print('白桌四图复核一致。')
    else:
        print(s)


if __name__=='__main__':
    main()
