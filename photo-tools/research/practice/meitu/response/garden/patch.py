#!/usr/bin/env python3
"""Compare the same starting colours at two separated locations. No masks reconstructed."""
from pathlib import Path
import numpy as np
import json, argparse, hashlib
from PIL import Image
from io import BytesIO
from field import SPEC, HERE, feat, interp, xy, clean


def raw(path):
    data=path.read_bytes()
    if hashlib.sha256(data).hexdigest()!=SPEC['sha256']:raise ValueError('Wrong input')
    return np.asarray(Image.open(BytesIO(data)),dtype=float)


def assess(path,t,step,limit):
    im=raw(path)
    def tiles(boxes):
        q=[]
        for x0,y0,x1,y1 in boxes:
            for y in range(y0,y1-step+1,step):
                for x in range(x0,x1-step+1,step):
                    if y+step>308 and y<=420 and (x<103 or x+step>191):continue
                    q.append([x,y])
        x0,y0=np.array(q).T
        x=x0[:,None]+np.tile(np.arange(step),step)
        y=y0[:,None]+np.repeat(np.arange(step),step)
        u,v=xy(x,y,t)
        a=feat(im[y,x].mean(axis=1))
        d=np.stack([feat(interp(im,u+dx,v+dy).mean(axis=1))-a
                   for dx,dy in [(0,0),(1,0),(-1,0),(0,1),(0,-1)]])
        return a,d
    a,da=tiles([SPEC['boxes'][z] for z in ('发顶','鬓发')])
    b,db=tiles([(111,364,185,399),(115,399,136,419),(170,409,207,429)])
    r=np.max(abs(a[:,None,:3]-b[None,:,:3]),axis=2)
    i,j=np.nonzero(r<=limit)
    used1=set(); used2=set();pairs=[]
    for k in np.lexsort((j,i,r[i,j])):
        if i[k] in used1 or j[k] in used2:continue
        pairs.append((i[k],j[k]));used1.add(i[k]);used2.add(j[k])
    if len(pairs)<4:return dict(n=len(pairs))
    u,v=np.array(pairs).T
    q=da[:,u];s=db[:,v]
    drift=np.stack([np.median(x-y,axis=0) for x in q for y in s])
    return dict(n=len(u),max0=r[u,v].max(),entry=[np.median(g,axis=0) for g in (a[u],b[v])],
                change=[np.median(g,axis=0) for g in (q[0],s[0])],gap=drift[0],
                low=drift.min(axis=0),high=drift.max(axis=0))

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('input',type=Path)
    parser.add_argument('--check',action='store_true')
    a=parser.parse_args()
    t=json.loads((HERE/'report.json').read_text())['registration']['transform']
    values=clean({str(n)+'px-'+str(lim):assess(a.input,t,n,lim)
        for n in (3,4,5) for lim in (6,10,14)})
    if a.check:
        old=json.loads((HERE/'match.json').read_text())
        assert values==old
    else:print(json.dumps(values,ensure_ascii=False,separators=(',',':')))

if __name__=='__main__':main()
