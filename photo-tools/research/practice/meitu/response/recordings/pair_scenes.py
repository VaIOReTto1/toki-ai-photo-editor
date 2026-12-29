#!/usr/bin/env python3
"""Compare two published sequences at the same displayed levels, with fixed initial pixels."""
import argparse, hashlib, json
from pathlib import Path
from copy import deepcopy
import numpy as np
from scipy import ndimage as nd
from PIL import Image
from io import BytesIO
from analysis import WINDOW, check_stream, Y
from measure import HERE

SEA=HERE.parent/'sea'
OFF=[(0,0),(-1,0),(1,0),(0,-1),(0,1)]

def read(p):
    return json.loads(p.read_text(encoding='utf-8'))

def portrait(folder):
    sources=read(SEA/'sources.json')
    images={}
    for code in ('P3','P4'):
        raw=(folder/(code+'.jpg')).read_bytes()
        if hashlib.sha256(raw).hexdigest()!=sources['files'][code]['sha256']:
            raise ValueError('Wrong image '+code)
        images[code]=np.asarray(Image.open(BytesIO(raw)))
    # Same coordinates as the P series in sea/measure.py, after excluding icons and UI.
    c=images['P3'][77:819,:494]
    d=images['P3'][49:791,530:]
    e=images['P4'][28:786,:504]
    y,x=np.mgrid[160:747,14:469].reshape(2,-1)
    y=y-77
    registration=read(SEA/'measurements.json')['registration']
    def rect(name,frame):
        a,b,s,t=registration[name]['transform']
        return frame,np.rint(a+s*x).astype(int),np.rint(b+t*y).astype(int)
    h=rect('Pd',d)
    return [(c,x,y),h,h,rect('Pe',e)]

def flower(path):
    cfg=deepcopy(read(HERE/'panels.json')['flower'])
    a,b=cfg['steps'][:2]
    assert (a['control'],b['control'])==('亮度','高光')
    assert [a['path'][0][1],a['path'][-1][1],b['path'][0][1],b['path'][-1][1]]==[0,20,0,10]
    wanted=[a['startSamples'],a['endSamples'],b['startSamples'],b['endSamples']]
    nominated=[s['path'][i][0] for s in [a,b] for i in (0,-1)]
    assert all(t in seq for t,seq in zip(nominated,wanted))
    cfg['steps']=[{'path':[[n,0]]} for seq in wanted for n in seq]
    frames=dict(check_stream(cfg,path.resolve()))
    u,v,w,h=WINDOW['flower']
    y,x=np.mgrid[v:v+h,u:u+w].reshape(2,-1)
    sets={'panel':nominated,'early':[s[0] for s in wanted],'late':[s[-1] for s in wanted]}
    return {k:[(frames[n],x,y) for n in ids] for k,ids in sets.items()},sets

# Each row is a location fixed on the starting preview. Never rebin by its adjusted value.
def measurements(views):
    initial,x,y=views[0]
    cols=initial[y,x].astype(int)
    z=initial@Y
    flat=(nd.maximum_filter(z,3)-nd.minimum_filter(z,3))[y,x]<=12
    tile=(4*(x-x.min())//(np.ptp(x)+1))+4*(4*(y-y.min())//(np.ptp(y)+1))
    levels=[];chroma=[];jitter=[];chroma_risk=[]
    for image,u,v in views:
        assert u.min()>1 and v.min()>1 and u.max()+2<image.shape[1] and v.max()+2<image.shape[0]
        rgb=image[v,u].astype(float)
        levels.append(rgb@Y)
        chroma.append(np.ptp(rgb,axis=1))
        for dx,dy in OFF[1:]:
            moved=image[v+dy,u+dx].astype(float)
            jitter.append(moved@Y-levels[-1])
            chroma_risk.append(np.ptp(moved,axis=1)-chroma[-1])
    def row(seq):
        a,d,h,e=seq
        return a,d-a,h-d,e-h,e-a
    values=np.column_stack((*row(levels),*row(chroma),*jitter,*chroma_risk))
    return cols,flat,tile,values

def describe(v):
    # independently shift each measured state by one pixel in the four directions or zero
    def risk(x,y):return np.max(np.abs(x[:,None]-y))
    def spread(q):
        a,d,h,e=np.insert(q.reshape(4,4),0,0,axis=1)
        return [risk(d,a),risk(e,h),risk(e,a)]
    return dict(Y=v[:5],C=v[5:10],offset=spread(v[10:26]),offsetC=spread(v[26:42]))

def bands(data):
    _,flat,_,values=data
    out={}
    for lo in (-1,0,55,110,165,220):
        m=flat if lo<0 else flat & (values[:,0]>=lo) & (values[:,0]<lo+55)
        if not m.any():continue
        out['all' if lo<0 else str(lo)]=dict(n=int(m.sum()),**describe(values[m].mean(axis=0)))
    return out

def tabulate(data,step,flat_only=True):
    rgb,flat,tile,values=data
    idx=np.flatnonzero(flat if flat_only else np.ones(len(flat),bool))
    keys=np.column_stack(((values[idx,0]//55).astype(int),rgb[idx]//step))
    labels,lab,n=np.unique(keys,axis=0,return_inverse=True,return_counts=True)
    val=values[idx]
    def sums(groups,size):
        return np.column_stack([np.bincount(groups,weights=v,minlength=size)
                               for v in np.column_stack((np.ones(len(groups)),val)).T])
    lab=lab.ravel()
    full=sums(lab,len(n))
    parts=sums(16*lab+tile[idx],16*len(n)).reshape(len(n),16,-1)
    return {tuple(label):np.vstack((a,a-b)) for label,a,b in zip(labels,full,parts) if a[0]>=20}

def common(left,right,verbose):
    keys=sorted(left.keys()&right.keys())
    out={}
    for band in ([-1,0,1,2,3,4] if verbose else [-1]):
        k=[p for p in keys if band<0 or p[0]==band]
        if not k:continue
        x,y=(np.stack([source[t] for t in k]) for source in [left,right])
        def match(i,j):
            a=x[:,i];b=y[:,j]
            w=np.minimum(a[:,0],b[:,0])
            good=w>=20
            if not good.any():return None
            def mean(v):return np.average(v[good,1:]/v[good,0:1],weights=w[good],axis=0)
            return mean(a),mean(b),int(w[good].sum())
        a,b,count=match(0,0)
        result=dict(nBins=len(k),weight=count,pink=describe(a),flower=describe(b),
                    gapY=a[:5]-b[:5],gapC=a[5:10]-b[5:10])
        sides=[match(i,0) for i in range(1,17)]+[match(0,i) for i in range(1,17)]
        available=[(u[:10]-v[:10]) for u,v,w in filter(lambda z:z is not None,sides)]
        if available:
            result['dropOne']=dict(n=len(available),low=np.min(available,axis=0),high=np.max(available,axis=0))
        out['all' if band<0 else str(band*55)]=result
    return out

def tight(left,right,step):
    # Sparse, exact or near-exact RGB ties. Do not call them repeated observations.
    def map_cells(table):
        rgb,flat,tile,val=table
        rows=rgb[flat]//step
        codes=(rows[:,0]*256+rows[:,1])*256+rows[:,2]
        keys,rev,n=np.unique(codes,return_inverse=True,return_counts=True)
        means=np.column_stack([np.bincount(rev.ravel(),weights=v)/n for v in val[flat].T])
        return keys,means,n,tile[flat],codes
    a,x,n,i,u=map_cells(left)
    b,y,m,j,v=map_cells(right)
    shared,s,t=np.intersect1d(a,b,assume_unique=True,return_indices=True)
    if not len(s):return None
    w=np.minimum(n[s],m[t])
    p=np.average(x[s],weights=w,axis=0)
    q=np.average(y[t],weights=w,axis=0)
    def support(area,codes):
        count=np.bincount(area[np.isin(codes,shared)],minlength=16)
        return [int((count>0).sum()),count.max()/count.sum()]
    return dict(nBins=len(w),weight=int(w.sum()),pink=describe(p),flower=describe(q),
                gapY=p[:5]-q[:5],gapC=p[5:10]-q[5:10],tiles=[support(i,u),support(j,v)])

def clean(a):
    if isinstance(a,dict):return {k:clean(v) for k,v in a.items()}
    if isinstance(a,(list,np.ndarray)):return [clean(v) for v in a]
    if isinstance(a,(float,np.floating)):return round(float(a),4)
    return a

def compare(folder,clip):
    p=measurements(portrait(folder))
    scenes,ids=flower(clip)
    table=bands(p)
    # Verify alignment and tone metric against independent processing of the Thai material.
    old=read(SEA/'measurements.json')['pink']
    for key,t in old.items():
        assert table[key]['n']==t['n']
        np.testing.assert_allclose(np.array(table[key]['Y'])[[1,3,4]],t['added'],atol=.02,rtol=0)
    out={'pink':table,'frames':ids}
    for code,views in scenes.items():
        f=measurements(views)
        d={'flower':bands(f),'finer':{str(v):tight(p,f,v) for v in (1,2,4)}}
        for width,flat in ([(8,True),(16,True),(24,True),(16,False)] if code=='panel' else [(16,True)]):
            a=tabulate(p,width,flat)
            b=tabulate(f,width,flat)
            d[str(width) if flat else 'allPixels']=common(a,b,width==16 and flat and code=='panel')
        out[code]=d
    return clean(out)

if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--folder',type=Path,required=True,help='Local P3.jpg and P4.jpg listed in sea/sources.json')
    ap.add_argument('--flower',type=Path,required=True)
    ap.add_argument('--check',action='store_true')
    opt=ap.parse_args()
    result=compare(opt.folder,opt.flower)
    if opt.check:
        if result!=read(HERE/'pair-scenes.json'):raise ValueError('Mismatch in the cross-scene study')
        print('Both scene sequences verified')
    else:
        print(json.dumps(result,ensure_ascii=False,separators=(',',':')))
