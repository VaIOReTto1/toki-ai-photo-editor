"""How much can two initially similar patches diverge when the surrounding light differs?"""
import argparse
from collections import Counter
from pathlib import Path
import json
import sys
import numpy as np
try:
    from scipy.spatial import cKDTree
except ImportError:  # Optional acceleration for the archived videos.
    cKDTree=None

HERE=Path(__file__).resolve().parent
REC=HERE.parents[1]/'response'/'recordings'
sys.path.insert(0,str(REC))
from analysis import WINDOW,Y,check_stream

MOVES=((0,0),(-1,0),(1,0),(0,-1),(0,1))
TESTS={'main':(8,3,25),'smaller':(6,3,25),'larger':(10,3,25),
       'tight':(8,2,25),'distinct':(8,3,35)}


def field(image, rect, n, full):
    x,y,w,h=rect
    # 1-pixel margin around all 5×5 cells. All cells have the same origin.
    nx,ny=(w-2)//n,(h-2)//n
    assert min(nx,ny)>5
    crop=image[y:y+h,x:x+w]
    a=crop[1:1+ny*n,1:1+nx*n].reshape(ny,n,nx,n,3).mean(axis=(1,3))
    lum=a@Y
    origin=a[2:-2,2:-2].reshape(-1,3)
    mid=lum[2:-2,2:-2].reshape(-1)
    surrounding=None
    if full:
        rings=[lum[j:j+ny-4,i:i+nx-4]for i in range(5)for j in range(5)if max(abs(j-2),abs(i-2))==2]
        assert len(rings)==16
        around=np.mean(rings,axis=0).reshape(-1)
        values=(crop[1:1+ny*n,1:1+nx*n]@Y).reshape(ny,n,nx,n)
        sd=values.std(axis=(1,3))[2:-2,2:-2].reshape(-1)
        surrounding=np.column_stack((origin,mid,sd,around))
    yy,xx=1+2*n,1+2*n
    levels=[mid]
    central=crop[yy-1:yy+(ny-4)*n+1,xx-1:xx+(nx-4)*n+1]@Y
    for dx,dy in MOVES[1:]:
        pts=central[1+dy:1+dy+(ny-4)*n,1+dx:1+dx+(nx-4)*n].reshape(ny-4,n,nx-4,n)
        levels.append(pts.mean(axis=(1,3)).reshape(-1))
    return surrounding,np.stack(levels)


def places(rect,n):
    x,y,w,h=rect
    a,b=(w-2)//n-4,(h-2)//n-4
    j,i=np.mgrid[:b,:a].reshape(2,-1)
    cols=1+(i+2)*n
    rows=1+(j+2)*n
    grid=(4*rows+2*n)//h*4+(4*cols+2*n)//w
    assert grid.min()>=0 and grid.max()<16
    return np.column_stack((cols+x,rows+y,grid))


def neighbours(table,items,tree):
    if tree is not None:
        return tree.query_ball_point(items,1+1e-11,p=np.inf,workers=1)
    return [np.nonzero(np.max(abs(table-row),axis=1)<=1+1e-11)[0] for row in items]


def matching(pre,pos,n,tol,limit):
    sel=np.nonzero((pre[:,3]>=15)&(pre[:,3]<=235)&
        (pre[:,:3].max(1)<248)&(pre[:,4]<=6))[0]
    if len(sel)<2:return np.empty((0,2),int)
    scaled=pre[sel,:5]/[tol,tol,tol,1.5,2]
    # Sparse candidates; choose by start colour, light and texture before looking at endpoints.
    lookup=cKDTree(scaled) if cKDTree is not None else None
    valid=[]
    for lo in range(0,len(sel),512):
        batches=neighbours(scaled,scaled[lo:lo+512],lookup)
        idx=np.repeat(sel[lo:lo+len(batches)],list(map(len,batches)))
        alt=sel[np.concatenate(batches)]
        npass=(pre[idx,5]-pre[alt,5]>=limit)&(np.max(np.abs(pos[idx,:2]-pos[alt,:2]),axis=1)>=5*n)
        if npass.any():valid.append(np.column_stack((idx[npass],alt[npass])))
    if not valid:return np.empty((0,2),int)
    tab=np.concatenate(valid)
    i,j=tab.T
    diff=np.abs(pre[i,:5]-pre[j,:5])
    order=np.lexsort((j,i,diff[:,4],diff[:,3],np.max(diff[:,:3],axis=1)))
    used=set()
    chosen=[]
    for k in order:
        a,b=i[k],j[k]
        if a in used or b in used:continue
        used.update((a,b))
        chosen.append(k)
    pairs=tab[chosen]
    assert len(np.unique(pairs))==2*len(pairs)
    return pairs

def inspect(step,checks,images,pos,n,tol,limit):
    a,b=step['startSamples'],step['endSamples']
    lead,finish=step['path'][0][0],step['path'][-1][0]
    pre=np.median([images[t][0]for t in a],axis=0)
    pairs=matching(pre,pos,n,tol,limit)
    out=dict(n=len(pairs),samples=[len(a),len(b)],passage=False,stable=0)
    if not len(pairs):return out
    l,r=pairs.T
    d=pre[l,5]-pre[r,5]
    assert np.all(d>=limit) and np.max(np.abs(pre[l,:3]-pre[r,:3]))<tol+1e-6
    assert np.max(np.abs(pre[l,3]-pre[r,3]))<=1.500001
    grid=[len(set(pos[indices,2]))for indices in (l,r)]
    coverage=min(len(a),len(b))>=3 and len(pairs)>=12 and min(grid)>=4
    out.update(cells=grid,passage=coverage)
    if not coverage:return out
    def levels(k):
        return images[k][1][:,l]-images[k][1][:,r]
    def frame(u,v):
        return np.median(levels(v)-levels(u),axis=1)
    v0=np.median([images[z][1]for z in a],axis=0)
    v1=np.median([images[z][1]for z in b],axis=0)
    shifts=v1-v0
    gaps=shifts[:,l]-shifts[:,r]
    typical=np.median(gaps[0])
    assert np.allclose(v0[0],pre[:,3])
    move=np.median(gaps,axis=1)
    post=np.median((v1[:,l]-v1[:,r])-(v0[0,l]-v0[0,r]),axis=1)
    temporal=np.stack([frame(u,v) for u in a for v in b])
    single=frame(lead,finish)
    controls=np.stack([frame(u,v) for u,v,_ in checks])
    threshold=max(1,np.max(np.abs(controls)))
    everything=np.r_[move,post,temporal.reshape(-1),single]
    lo,hi=min(everything),max(everything)
    stable=1 if lo>threshold else (-1 if hi< -threshold else 0)
    out.update(stable=stable,baseline=np.median(pre[l,3]-pre[r,3]),neighbour=np.median(d),
        y0=[np.median(pre[i,3])for i in (l,r)],after=[np.median(shifts[0,i])for i in (l,r)],
        y=typical,spread=np.percentile(gaps[0],[10,90]),share=np.mean(gaps[0]>0),
        each=[move.min(),move.max()],last=[post.min(),post.max()],
        time=[temporal.min(),temporal.max()],observed=single[0],
        emptyMax=np.max(np.abs(controls)),limits=[lo,hi])
    return out


def clip(key,source,path):
    chosen=[(i,t)for i,t in enumerate(source['steps'],1)if t['lastReading']=='held']
    frames={i for _,v in chosen for i in v['startSamples']+v['endSamples']+[v['path'][0][0],v['path'][-1][0]]}
    frames.update(t for a,b,_ in source['checks']for t in [a,b])
    shots=dict(source,steps=[dict(path=[[i,0]])for i in sorted(frames)])
    starts={f for _,step in chosen for f in step['startSamples']}
    rows={i:dict(control=t['control'],setting=t['path'][-1][1]) for i,t in chosen}
    sizes=sorted({t[0] for t in TESTS.values()})
    box=WINDOW[key]
    pos={n:places(box,n)for n in sizes}
    images={n:{}for n in sizes}
    for f,im in check_stream(shots,path):
        for n in sizes:images[n][f]=field(im,box,n,f in starts)
    for i,t in chosen:
        for label,(n,tol,limit) in TESTS.items():
            rows[i][label]=inspect(t,source['checks'],images[n],pos[n],n,tol,limit)
    return rows


def collect(folders):
    sources=json.loads((REC/'panels.json').read_text())
    out={}
    for key,item in sources.items():
        path=item['url'].split('?')[0].split('/')[-1]+'.mp4'
        video,=[d/path for d in folders if (d/path).is_file()]
        out[key]=clip(key,item,video)
        print(key,len(out[key]),file=sys.stderr,flush=True)
    return tidy(out)


def tidy(x):
    if isinstance(x,dict):return {str(k):tidy(v)for k,v in x.items()}
    if isinstance(x,(tuple,np.ndarray,list)):return [tidy(t)for t in x]
    if isinstance(x,(float,np.floating)):return round(float(x),5)
    if isinstance(x,np.integer):return int(x)
    return x


def summary(data):
    rows=[r for a in data.values()for r in a.values()]
    assert len(rows)==41
    agreement=[]
    for key,table in data.items():
        for n,item in table.items():
            vals=[item[k]['stable']for k in TESTS]
            if len(set(vals))==1 and vals[0]:
                agreement.append(f'{key}-{n}')
    result={}
    for k in TESTS:
        valid=[v[k]for v in rows if v[k]['passage']]
        result[k]=dict(passages=len(valid),stable=Counter(v['stable']for v in valid))
    return tidy(dict(counts=result,agreement=agreement))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('folders',type=Path,nargs='*')
    p.add_argument('--check',action='store_true')
    args=p.parse_args()
    path=HERE/'readings.json'
    data=collect(args.folders)if args.folders else json.loads(path.read_text())
    if args.check:
        assert data==json.loads(path.read_text())
        print(summary(data))
    else:print(json.dumps(data,ensure_ascii=False,allow_nan=False,separators=(',',':')))
