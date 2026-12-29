#!/usr/bin/env python3
"""Compare patches fixed by the original measurements, without choosing any by their outcome."""
import argparse
from copy import deepcopy
from itertools import combinations
from pathlib import Path
import json
import numpy as np
from analysis import Y, check_stream
from measure import HERE


def nonoverlap(a,b):
    x,y,w,h=a
    r,s,d,e=b
    return x+w<=r or r+d<=x or y+h<=s or s+e<=y


def locations(region,n):
    x,y,w,h=region
    yy,xx=np.mgrid[y+1:y+h-n:n,x+1:x+w-n:n]
    return xx.ravel(),yy.ravel()


def tile_means(image,region,n):
    x,y=locations(region,n)
    rows=y[:,None]+np.repeat(np.arange(n),n)
    cols=x[:,None]+np.tile(np.arange(n),n)
    # Fixed boxes with all four one-pixel shifts kept inside each old rectangle.
    offsets=[(0,0),(-1,0),(1,0),(0,-1),(0,1)]
    cells=[]
    for dx,dy in offsets:
        pixels=image[rows+dy,cols+dx].astype(float)
        rgb=pixels.mean(axis=1)
        yb=rgb@Y
        r,g,b=rgb.T
        cells.append(np.column_stack((rgb,yb,np.ptp(rgb,axis=1),r-b,g-(r+b)*.5)))
        if dx==0 and dy==0:
            spread=(pixels@Y).std(axis=1)
    return np.stack(cells),spread


def pick(a,b,sd_a,sd_b,mode):
    # Starts only. Never reuse a tile within one pair of ROIs in this step.
    color=np.abs(a[:,None,:3]-b[None,:,:3]).max(axis=2)
    light=np.abs(a[:,None,3]-b[None,:,3])
    texture=np.abs(sd_a[:,None]-sd_b[None,:])
    allowed=(sd_a[:,None]<=12)&(sd_b[None,:]<=12)&(texture<=4)&(light<=2)
    if mode=='rgb':
        allowed&=color<=5
        cost=color
    elif mode=='tone':
        allowed&=color>=18
        cost=light
    else:
        raise ValueError(mode)
    i,j=np.nonzero(allowed)
    order=np.lexsort((j,i,texture[i,j],cost[i,j]))
    ma=set();mb=set();chosen=[]
    for k in order:
        u,v=int(i[k]),int(j[k])
        if u in ma or v in mb:continue
        ma.add(u);mb.add(v);chosen.append((u,v))
    return np.asarray(chosen,dtype=int).reshape((-1,2))


def profile(base,post,spread,pairs,i,j,mode):
    x,z=pairs.T
    a=base[i][:,x]; b=base[j][:,z]
    u=post[i][:,x]; v=post[j][:,z]
    d1=u-a; d2=v-b
    delta=d1-d2
    gap=np.median(delta[0],axis=0)
    # Do not change which tiles matched. Vary the two sets of boxes independently.
    # Sensitivity to placement (move pre + post) differs from misregistration (post only).
    def jitter(p,q):
        alt=np.median(p[:,None]-q[None,:],axis=2)
        return np.max(np.abs(alt-gap),axis=(0,1))
    placement=jitter(d1,d2)
    registration=jitter(u-a[:1],v-b[:1])
    spreadgap=np.percentile(delta[0],[10,90],axis=0)
    yerr=np.max(np.abs(a[0,:,3]-b[0,:,3]))
    rgbdiff=np.abs(a[0,:,:3]-b[0,:,:3]).max(axis=1)
    diff=np.max(np.abs(spread[i][x]-spread[j][z]))
    return dict(mode=mode,zones=[i,j],n=len(pairs),matched=[yerr,rgbdiff.min(),rgbdiff.max(),diff],
        start=[np.median(q[0],axis=0) for q in (a,b)],
        delta=[np.median(d[0],axis=0) for d in (d1,d2)],gap=gap,shift=placement,registration=registration,q1090=spreadgap)


def clip(key,source,path,n):
    selected=[]
    cfg=deepcopy(source)
    regions=source['regions']
    for i,step in enumerate(source['steps'],1):
        if step['lastReading']!='held' or step['control'] in ('锐化','结构','清晰度'):
            continue
        selected.append((i,step))
    needed={f for _,step in selected for f in step['startSamples']+step['endSamples']}
    cfg['steps']=[{'path':[[f,0]]} for f in sorted(needed)]
    data={f:{r:tile_means(im,rect,n) for r,rect in regions.items()} for f,im in check_stream(cfg,path)}
    results=[]
    for index,s in selected:
        start=s['startSamples']; end=s['endSamples']
        def by_t(frames,r,metric):
            return np.median([data[f][r][metric] for f in frames],axis=0)
        pre={r:by_t(start,r,0) for r in regions}
        post={r:by_t(end,r,0) for r in regions}
        sd={r:by_t(start,r,1) for r in regions}
        pairs=[]
        for i,j in combinations(regions,2):
            if not nonoverlap(regions[i],regions[j]):continue
            if not pre[i].shape[1] or not pre[j].shape[1]:continue
            for mode in ('tone','rgb'):
                matches=pick(pre[i][0],pre[j][0],sd[i],sd[j],mode)
                if len(matches)<5:continue
                item=profile(pre,post,sd,matches,i,j,mode)
                # Verify at exactly the same locations using the named zero and final
                # frames instead of the medians of the selected time points.
                ref={r:data[s['path'][0][0]][r][0] for r in [i,j]}
                stop={r:data[s['path'][-1][0]][r][0] for r in [i,j]}
                a,b=matches.T
                d=(stop[i][0,a]-ref[i][0,a])-(stop[j][0,b]-ref[j][0,b])
                item['frameGap']=np.median(d,axis=0)
                pairs.append(item)
        short=len(start)<3 or (max(start)-min(start))*5<source['fps']
        results.append(dict(step=index,control=s['control'],setting=s['path'][-1][1],short=short,pairs=pairs))
    return results


def clean(x):
    if isinstance(x,dict):return {k:clean(v) for k,v in x.items()}
    if isinstance(x,(list,np.ndarray)):return [clean(v) for v in x]
    if isinstance(x,(float,np.floating)):return round(float(x),3)
    return x


def main():
    p=argparse.ArgumentParser(description=__doc__)
    panels=json.loads((HERE/'panels.json').read_text(encoding='utf-8'))
    for k in panels:p.add_argument('--'+k,type=Path)
    p.add_argument('--edge',type=int,choices=(6,8,10),default=8)
    p.add_argument('--check',action='store_true')
    a=p.parse_args()
    result={k:clean(clip(k,s,getattr(a,k).resolve(),a.edge)) for k,s in panels.items() if getattr(a,k)}
    if not result:p.error('At least one verified silent tutorial is required')
    if a.check:
        old=json.loads((HERE/f'materials-{a.edge}.json').read_text(encoding='utf-8'))
        for k,t in result.items():
            if t!=old[k]:raise ValueError('Changed matched blocks in '+k)
            print(k,len(t),sum(len(z['pairs']) for z in t))
    else:print(json.dumps(result,ensure_ascii=False,separators=(',',':')))


if __name__=='__main__':main()
