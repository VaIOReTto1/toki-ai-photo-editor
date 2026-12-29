"""Within-region colour at an equal lightness. Never export a picture."""
import argparse
from functools import lru_cache
import json
from pathlib import Path
import sys
import numpy as np

HERE=Path(__file__).resolve().parent
CAMERA=HERE.parents[1]/'light-scenes'
sys.path.insert(0,str(CAMERA))
from review_sources import get_frame,tools

def read(folder,base):
    return json.loads((folder/(base+'.json')).read_text(encoding='utf-8'))


def inputs():
    for folder in (CAMERA/'japan',HERE.parent/'photo',HERE.parent/'snow'):
        for x in read(folder,'pairs'):
            if x['id']=='SN03':continue
            yield x,read(folder,'measurements')[x['id']]
    folder=HERE.parent/'photo'
    for x in read(folder,'transitions'):
        yield x,read(folder,'transition_measurements')[x['id']]


def components(pixels):
    v=pixels.astype(np.float64)/255
    lin=np.where(v<=.04045,v/12.92,((v+.055)/1.055)**2.4)
    tri=lin@np.array([[.4124564,.3575761,.1804375],
                      [.2126729,.7151522,.0721750],
                      [.0193339,.1191920,.9503041]]).T/[.95047,1,1.08883]
    limit=6/29
    f=np.where(tri>limit**3,np.cbrt(tri),tri/(3*limit**2)+4/29)
    x,y,z=np.moveaxis(f,-1,0)
    ok=(np.min(tri,axis=-1)>limit**3)&(np.max(pixels,axis=-1)<250)
    raw=np.stack((500*(x-y),200*(y-z)),axis=-1)
    eq=raw*(76/(116*y))[...,None]
    return raw,eq,ok


def summarize(rgb,box,radius,reference):
    assert tools.measure(rgb,box)==reference
    x,y,right,bottom=box
    w,h=right-x,bottom-y
    span=2*radius+1
    patch=rgb[y-radius:bottom+radius,x-radius:right+radius]
    assert patch.shape[:2]==(h+span-1,w+span-1)
    raw,eq,ok=components(patch)
    samples=[]
    for j in range(span):
        for i in range(span):
            at=np.s_[j:j+h,i:i+w]
            use=ok[at]
            line=[use.mean(),*raw[at].mean(axis=(0,1))]
            if use.any():line+=[*raw[at][use].mean(axis=0),*eq[at][use].mean(axis=0)]
            else:line+=[np.nan]*4
            samples.append(line)
    a=np.stack(samples)
    def fmt(v):
        return round(float(v),5) if np.isfinite(v)else None
    return [[fmt(x)for x in row] for row in (a[len(a)//2],a.min(axis=0),a.max(axis=0))]


def scan(folder):
    @lru_cache(maxsize=4)
    def frame(x):
        return get_frame(folder,json.loads(x))
    out={}
    for pair,measure in inputs():
        p=pair['id']
        data=[frame(json.dumps(pair[name],sort_keys=True))for name in ('before','after')]
        out[p]={}
        for name,pos in pair['regions'].items():
            rects=pos if len(pos)==2 else [pos,pos]
            out[p][name]=[summarize(rgb,b,measure['shift'],detail)
                 for rgb,b,detail in zip(data,rects,measure['regions'][name],strict=True)]
    return out

def delta(ends,axis):
    a,b=ends
    return [b[0][axis]-a[0][axis], b[1][axis]-a[2][axis], b[2][axis]-a[1][axis]]


def decide(change,threshold):
    _,lo,hi=change
    return -1 if hi< -threshold else (1 if lo>threshold else 0)


def calculate(data,coverage=.70,minchange=2,legs=False):
    whole={}
    for k,regions in data.items():
        if ('-'in k)!=legs:continue
        use={name:ends for name,ends in regions.items() if min(e[1][0]for e in ends)>=coverage}
        whole[k]=use
    report=dict(n=len(whole),boxes=sum(len(v) for k,v in data.items()if ('-'in k)==legs),
                usable=sum(len(d) for d in whole.values()),picturesWithTwo=sum(len(d)>=2 for d in whole.values()))
    for label,i in [('aStar',3),('bStar',4)]:
        table=np.zeros((3,3),dtype=int)
        eligible=[0,0]
        any_both=[0,0]
        for k,regions in whole.items():
            changes=[(decide(delta(ends,i),minchange),decide(delta(ends,i+2),minchange))for ends in regions.values()]
            for a,b in changes:table[a+1,b+1]+=1
            for idx in (0,1):
                signs={x[idx] for x in changes}
                eligible[idx]+=int(any(signs))
                any_both[idx]+=int(-1 in signs and 1 in signs)
        assert table.sum()==report['usable']
        report[label]=dict(matrix=table.tolist(),withChange=eligible,opposite=any_both)
    return report


def results(data):
    cases={q['id']:set(q['regions'])for q,_ in inputs()}
    assert cases=={k:set(v)for k,v in data.items()}
    for regions in data.values():
        for pair in regions.values():
            assert len(pair)==2
            for sample in pair:
                assert len(sample)==3
                assert all(len(r)==7 for r in sample)
                for mid,lo,hi in zip(*sample):
                    if lo is None:assert hi is None
                    else:assert lo<=mid<=hi
                assert 0<=sample[1][0]<=sample[2][0]<=1
    return {tag:{str(support):{str(step):calculate(data,support,step,legs)for step in (1,2,4)}
                 for support in (.7,.9)} for tag,legs in [('pairs',False),('steps',True)]}


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--photos',type=Path)
    parser.add_argument('--check',action='store_true')
    args=parser.parse_args()
    data=read(HERE,'regions')
    if args.photos:
        assert scan(args.photos)==data
    summary=results(data)
    if args.check:
        assert summary==read(HERE,'summary')
        print('Checked region ranges and effects on the registered pairs and intermediate steps.')
    else:
        print(json.dumps(summary,ensure_ascii=False,indent=2))
