"""Inspect existing silent screen recordings, without creating images or altering any files."""
from collections import Counter
from pathlib import Path
import argparse
import json
import sys
import subprocess
import numpy as np

HERE=Path(__file__).resolve().parent
REC=HERE.parents[1]/'response'/'recordings'
sys.path.insert(0,str(REC))
from measure import selection,verify_video

FENCE=(245,250,253)
FIELDS='meanY max Y all color R G B'.split()


def capture(folder,items):
    source=items['url'].split('?')[0].rsplit('/',1)[1]+'.mp4'
    file,=[d/source for d in folder if (d/source).is_file()]
    verify_video(file,items)
    segments=[s for s in items['steps'] if relevant(s)]
    ids=sorted(set(i for s in segments for i in s['startSamples']+s['endSamples']) |
               {n for a,b,_ in items['checks'] for n in (a,b)})
    cmd=['ffmpeg','-nostdin','-v','error','-threads','2','-filter_threads','1',
         '-protocol_whitelist','file,pipe','-i',str(file),'-map','0:v:0','-an',
         '-vf','select='+selection(ids),'-fps_mode','passthrough',
         '-pix_fmt','rgb24','-f','rawvideo','pipe:1']
    w,h=items['size']
    boxes=items['regions']
    for l,t,a,b in boxes.values():
        assert min(l,t)>0 and l+a<w and t+b<h
    with subprocess.Popen(cmd,stdout=subprocess.PIPE,stdin=subprocess.DEVNULL) as process:
        for i in ids:
            frame=np.frombuffer(process.stdout.read(w*h*3),np.uint8).reshape(h,w,3)
            yield i,{name:frame[t-1:t+b+1,l-1:l+a+1] for name,(l,t,a,b) in boxes.items()}
        assert process.stdout.read(1)==b'' and process.wait()==0


def relevant(s):
    return s['lastReading']=='held' and min(len(s[k])for k in ('startSamples','endSamples'))>=3


def nine(a):
    # Sum the nine offsets without repeated copies, using the shared interior.
    h,w=a.shape
    v=a.sum(axis=1)
    sums=np.array([v[i:h-2+i].sum()for i in range(3)])
    out=[]
    for i in range(3):
        vv=a[i:h+i-2,:]
        for j in range(3):
            out.append(sums[i]-vv[:,:j].sum()-vv[:,w-2+j:].sum())
    return np.array(out)/((h-2)*(w-2))


def stats(region,k):
    y=(region.astype(float)@[2126.,7152.,722.])/10000
    mx=region.max(axis=-1)
    mask=mx>=k
    counts=[mask,y>=k,region.min(axis=-1)>=k,mask & (y<k)]
    counts.extend([band>=k for band in np.moveaxis(region,-1,0)])
    cols=np.stack([nine(y)]+[100*nine(np.asarray(q,dtype=int)) for q in counts],axis=1)
    assert np.allclose(cols[:,1]-cols[:,2],cols[:,4])
    assert np.all(cols[:,2]+1e-8>=cols[:,3])
    return cols


def summary(frames,ids):
    v=np.stack([frames[i] for i in ids])
    return np.array([np.median(v[:,4],axis=0),v.min(axis=(0,1)),v.max(axis=(0,1))])


def step(areas,pixels,checks,s,k):
    before,after=[s[q]for q in ('startSamples','endSamples')]
    a,b=[summary(areas,v) for v in (before,after)]
    d=b-a[[0,2,1]]
    base=np.max([abs(areas[i][4]-areas[j][4])for i,j,_ in checks],axis=0)
    large=np.maximum(5,base)
    gain,loss=d[1]>large,d[2]<-large
    events=[]
    if gain[1]:events.append('high')
    if loss[1]:events.append('low')
    if gain[1] or loss[1]:
        if max(abs(d[1,2]),abs(d[2,2]))<=1:events.append('hidden' if gain[1] else 'quiet')
        if (gain[1] and d[2,0]<-max(1,base[0])) or (loss[1] and d[1,0]>max(1,base[0])):
            events.append('againstMean' if gain[1] else 'reverse')
    record=dict(delta=d[0,:5].round(4).tolist(),events=events)
    if events:
        on,off=[np.array([pixels[i]>=k for i in ids]) for ids in (after,before)]
        change=[100*np.mean(active.all(axis=0) & ~inactive.any(axis=0))
                for active,inactive in ((on,off),(off,on))]
        record.update(a=a[0].round(4).tolist(),b=b[0].round(4).tolist(),
                      bounds=d[1:].round(4).tolist(),floor=base.round(4).tolist(),
                      moved=np.round(change,4).tolist())
    return record


def scan(m,folder):
    frames={key:{} for key in m['regions']}
    for i,pieces in capture(folder,m):
        for key,piece in pieces.items():
            frames[key][i]=piece.copy()
    selected={j:s for j,s in enumerate(m['steps'],1) if relevant(s)}
    output={}
    for area,data in frames.items():
        pixels={n:x[1:-1,1:-1].max(axis=2) for n,x in data.items()}
        for k in FENCE:
            area_stats={n:stats(v,k)for n,v in data.items()}
            for j,s in selected.items():
                result=step(area_stats,pixels,m['checks'],s,k)
                output.setdefault(k,{}).setdefault(j,{})[area]=result
    return output


def calculate(folder):
    meta=json.loads((REC/'panels.json').read_text())
    readings={name:scan(m,folder) for name,m in meta.items()}
    summary={}
    for k in FENCE:
        rows=[(source,i,label,v)for source,values in readings.items()
                for i,areas in values[k].items()for label,v in areas.items()]
        unique=lambda key:len(set((f,i) for f,i,_,v in rows if key in v['events']))
        summary[k]={'n':len(rows),'steps':len({(s,i)for s,i,_,_ in rows}),'events':{}}
        for flag in ['high','low','hidden','quiet','againstMean','reverse']:
            sources=Counter(f for f,_,_,v in rows if flag in v['events'])
            summary[k]['events'][flag]=dict(n=sum(sources.values()),steps=unique(flag),sources=sources)
    return json.loads(json.dumps(dict(fields=FIELDS,summary=summary,readings=readings),allow_nan=False))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('directories',nargs='+',type=Path)
    p.add_argument('--check',action='store_true')
    args=p.parse_args()
    doc=calculate(args.directories)
    if args.check:
        assert doc==json.loads((HERE/'summary.json').read_text())
        print('Recorded values, thresholds and old control bounds verified')
    else:
        print(json.dumps(doc,separators=(',',':')))
