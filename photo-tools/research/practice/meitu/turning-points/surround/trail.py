"""Keep original matched centres through successive consecutive registered controls."""
from near import (Y as nearY, HERE, REC, WINDOW, check_stream, field, places, matching,
                  tidy, Path, json, np, argparse)
import sys

# Visible intervals already read in lag/windows.md.
WINDOWS={
    'hat':[(45,63),(94,109),(110,121),(165,176),
           (177,187),(213,263),(264,272),(325,345)],
    'duo':[(16,18),(58,80),(84,90),(120,130),
           (135,139),(166,180),(184,191),(238,248),(196,202),(214,220)],
    'flower':[(247,257),(291,310),(313,320),(342,351),
              (352,362),(393,411)],
}
VIEWS={'main':(8,3,25,0),'stricter':(8,2,25,0),
       'wide':(8,3,35,0),'shifted':(8,3,25,4),
       'smaller':(6,3,25,0),'larger':(10,3,25,0)}


def analyze(pos,frames,n,tol,limit,count):
    pre=np.median(frames[0],axis=0)
    pairs=matching(pre,pos,n,tol,limit)
    if not len(pairs):
        return dict(n=0,ok=False)
    a,b=pairs.T
    cells=[len(set(pos[q,2])) for q in (a,b)]
    if len(a)<12 or min(cells)<4:
        return dict(n=len(a),ok=False,cells=cells)
    medians=np.stack([np.median(d,axis=0) for d in frames])
    assert all(np.allclose(f[:,:,:3]@nearY,f[:,:,3]) for f in frames)
    def diffs(x):
        return x[:,a]-x[:,b]
    def location(delta):
        return dict(y=np.median(delta),range=np.percentile(delta,[10,90]),
                    below=np.mean(delta< -2),above=np.mean(delta>2))
    def readings(which):
        win=[]
        for f in frames:
            l=len(f)
            region={'early':slice(0,(l+1)//2),'late':slice(l//2,None),'tail':slice(-3,None)}
            win.append(np.median(f[region[which],:,3],axis=0))
        g=diffs(np.stack(win))
        return np.median(g-g[0],axis=1)
    raw=diffs(medians[:,:,3])
    values=raw-raw[0]
    channels=diffs(medians[:,:,:3])
    traj=[d[:,:,3]for d in frames]
    drift=[]
    for t in traj:
        # Inter-frame variation on the same centres, not a measure of frame quality.
        delta=t-t[-1]
        drift.append([np.median(np.abs(delta[:,np.r_[a,b]]),axis=1).max(),
                      np.max(np.abs(np.median(diffs(delta),axis=1)))])
    end=values[1:count:2]
    steps=raw[1:count:2]-raw[:count:2]
    hand=raw[2:count:2]-raw[1:count-1:2]
    assert np.allclose(np.cumsum(steps+np.vstack([np.zeros(len(a)),hand]),axis=0),end)
    return dict(n=len(a),ok=True,cells=cells,origin=np.median(raw[0]),
                initialNear=np.median(diffs(medians[:,:,5])[0]),
                steps=[location(x)for x in steps],
                breaks=[location(x)for x in hand],
                last=[location(x)for x in end],
                windows=[location(x)for x in values],
                channels=np.median(channels-channels[0],axis=1),
                brightAndDark=[np.median(medians[:,idx,3]-pre[idx,3],axis=1) for idx in (a,b)],
                spread=drift,bands={k:readings(k) for k in ('early','late','tail')},
                sample=[dict(xy=pos[idx,:2],rgb=medians[:,idx,:3],y=medians[:,idx,3],
                             nearby=pre[idx,5])for idx in (a[0],b[0])])


def one(key,source,folders):
    path=source['url'].split('?')[0].split('/')[-1]+'.mp4'
    file,=[d/path for d in folders if (d/path).is_file()]
    intervals=WINDOWS[key]
    count=6 if key=='flower' else 8
    sub=source['steps'][:count//2]
    for step,start,end in zip(sub,intervals[::2],intervals[1::2]):
        assert start[0]<=step['path'][0][0]<=start[1]
        assert end[0]<=step['path'][-1][0]<=end[1]
    marks={f:i for i,(a,b) in enumerate(intervals)for f in range(a,b+1)}
    assert len(marks)==sum(b-a+1 for a,b in intervals)
    clip=dict(source,steps=[dict(path=[[i,0]])for i in sorted(marks)])
    x,y,w,h=WINDOW[key]
    grids={(n,d):[x+d,y+d,w-d,h-d]for n,_,_,d in VIEWS.values()}
    arrays={code:[[]for _ in intervals]for code in grids}
    for f,im in check_stream(clip,file):
        for code,box in grids.items():
            arrays[code][marks[f]].append(field(im,box,code[0],True)[0])
    arrays={k:[np.stack(s)for s in spans] for k,spans in arrays.items()}
    cp={name:analyze(places(grids[n,d],n),arrays[n,d],n,tol,limit,count)
        for name,(n,tol,limit,d) in VIEWS.items()}
    return dict(steps=[(v['control'],v['path'][-1][1])for v in sub],frames=len(marks),
                intervals=intervals,results=cp)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folders',type=Path,nargs='+')
    parser.add_argument('--check',action='store_true')
    args=parser.parse_args()
    data=json.loads((REC/'panels.json').read_text())
    out={}
    for name in WINDOWS:
        out[name]=tidy(one(name,data[name],args.folders))
        print(name,out[name]['frames'],file=sys.stderr,flush=True)
    if args.check:
        assert out==json.loads((HERE/'trail.json').read_bytes())
        print('Rechecked fixed pairs over all selected light controls.')
    else:print(json.dumps(out,ensure_ascii=False,allow_nan=False,separators=(',',':')))
