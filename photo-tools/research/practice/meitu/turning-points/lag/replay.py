"""Read original silent frames only. Numerical summaries, never images, are returned."""
import argparse
import itertools
import json
from pathlib import Path
import subprocess as sp
import sys
import numpy as np

HERE = Path(__file__).resolve().parent


def locate():
    for folder in HERE.parents:
        for r in (folder,folder/'toki-ai-photo-editor'/'photo-tools'/'research'/'practice'/'meitu'):
            if (r/'response'/'recordings'/'panels.json').is_file() and (r/'light-scenes'/'video'/'keyframes.json').is_file():
                return r
    raise FileNotFoundError('Place within the Meitu study or its workspace')

REPO = locate()
sys.dont_write_bytecode = True
REC = REPO/'response'/'recordings'
VS = REPO/'light-scenes'/'video'
sys.path.insert(0,str(REC))
from measure import verify_video
def read(p):
    return json.loads(p.read_text('utf-8'))
META = read(REC/'panels.json')
KEY = read(VS/'keyframes.json')
HOLDS = read(REC/'holds.json')
OLD = read(REC/'results.json')
STEPS = {'hat':[1,2,3,4], 'flower':[1,2,3], 'sunset':[1,2,3], 'blossom':[2], 'duo':[1,2,3,4,6]}
# Scan ranges, number rectangle, red control label rectangle strip and half-width.
SPEC = {
    'hat': ([(20,352)], (15,1059,101,1090), (0,1341,720,1371),44),
    'flower': ([(226,420)], (229,1067,308,1098), (208,1320,873,1349),40),
    'sunset': ([(267,597)], (550,760,614,791), (541,905,1079,931),35),
    'blossom': ([(151,212)], (93,1480,197,1522), (80,1701,999,1738),55),
    'duo': ([(1,264),(306,413)], (5,965,98,1009), (0,1157,750,1195),53),
}
SKIP = {'hat':{225,895},'flower':{296},'sunset':{300,1063},'blossom':set(),'duo':{22,40,196,214}}

def refs(k):
    return [(a,b) for a,b,_ in META[k]['checks'] if a not in SKIP[k]]

def stream(k,dirs):
    panel=META[k]
    name=panel['url'].split('feed_id=')[-1]+'.mp4'
    path=next((d/name for d in dirs if (d/name).is_file()),None)
    if path is None:
        raise FileNotFoundError(name)
    verify_video(path,panel)
    w,h=panel['size']
    ranges=SPEC[k][0]
    intervals=[(a,a) for r in refs(k) for a in r if not any(i<=a<=j for i,j in ranges)]
    picks=sorted(set(intervals+ranges))
    ids=[f for a,b in picks for f in range(a,b+1)]
    filt='+'.join(f'between(n\\,{a}\\,{b})' for a,b in picks)
    args=['ffmpeg','-nostdin','-v','error','-threads','2','-filter_threads','1','-protocol_whitelist','file,pipe','-i',str(path),'-map','0:v:0','-an','-vf','select='+filt,'-fps_mode','passthrough','-pix_fmt','rgb24','-f','rawvideo','pipe:1']
    with sp.Popen(args,stdin=sp.DEVNULL,stdout=sp.PIPE) as p:
        for n in ids:
            data=p.stdout.read(3*w*h)
            if len(data)!=3*w*h:
                raise RuntimeError('Missing frame '+str(n))
            yield n,np.frombuffer(data,np.uint8).reshape(h,w,3)
        if p.stdout.read(1) or p.wait()!=0:
            raise RuntimeError('Unexpected decoder output')

def label(rgb,spec):
    _,(x,y,r,b),(x1,y1,r1,b1),hw=spec
    number=rgb[y:b,x:r,1].copy()
    word=rgb[y1:b1,x1:r1].astype(np.int16)
    red=np.maximum(0,word[:,:,0]-np.maximum(word[:,:,1],word[:,:,2])-22)
    weight=red.sum(axis=0)
    if weight.sum()==0:
        return number,0,np.zeros((b1-y1,2*hw),np.uint8)
    loc=int(round(float(np.dot(weight,np.arange(len(weight)))/weight.sum())))
    loc=max(hw,min(loc,len(weight)-hw))
    return number,loc+x1,red[:,loc-hw:loc+hw].astype(np.uint8)

def regions(rgb,reg):
    # Shift both ends by the same offsets. Mean luminance and mean pixelwise RGB range.
    result=[]
    for x,y,w,h in reg.values():
        if x<1 or y<1 or x+w>=rgb.shape[1] or y+h>=rgb.shape[0]:
            raise ValueError('Unusable box')
        a=rgb[y-1:y+h+1,x-1:x+w+1].astype(np.int32)
        planes=np.stack((2126*a[:,:,0]+7152*a[:,:,1]+722*a[:,:,2],a.max(2)-a.min(2)),2)
        total=planes.sum(axis=(0,1))
        top=planes[:2].sum(axis=1)
        bottom=planes[-2:].sum(axis=1)
        byrow=[top.sum(0),top[0]+bottom[1],bottom.sum(0)]
        vals=[]
        for i in range(3):
            rest=total-byrow[2-i]
            left=planes[i:i+h,:2].sum(axis=0)
            right=planes[i:i+h,-2:].sum(axis=0)
            vals.extend([rest-right.sum(0),rest-left[0]-right[1],rest-left.sum(0)])
        result.append(np.asarray(vals)/np.array([10000*w*h,w*h]))
    return np.asarray(result)

def extract(k,dirs):
    stats={}
    digits={}
    words={}
    pos={}
    for n,rgb in stream(k,dirs):
        if any(a<=n<=b for a,b in SPEC[k][0]):
            digits[n],pos[n],words[n]=label(rgb,SPEC[k])
        stats[n]=regions(rgb,META[k]['regions'])
    return stats,digits,words,pos

def anchors(k):
    """Preselected zeros and holds first, then the other original path readings."""
    planned=[]
    other=[]
    for j in STEPS[k]:
        path=META[k]['steps'][j-1]['path']
        planned.append((j,0,path[0][0],'zero'))
        for hold in next(s for s in HOLDS[k] if s['step']==j)['holds']:
            ix=hold['frames']
            planned.append((j,hold['value'],ix[len(ix)//2],hold['kind']))
        other.extend((j,v,f,'path') for f,v in path[1:])
    return planned+other

def similarity(arrays,anchors_ix):
    a=np.stack(list(arrays.values())).astype(float).reshape(len(arrays),-1)
    a/=np.maximum(1,np.linalg.norm(a,axis=1,keepdims=True))
    return a[anchors_ix]@a.T

def collect(k,dirs):
    stats,digits,words,pos=extract(k,dirs)
    ix=list(digits)
    anchors_ix=[ix.index(f) for j,v,f,t in anchors(k)]
    return dict(fr=list(stats),q=list(stats.values()),ix=ix,dx=similarity(digits,anchors_ix),
                wx=similarity(words,anchors_ix),cx=list(pos.values()))

def span(f,ix,ok):
    a=b=ix.index(f)
    if not ok[a]:
        raise ValueError(f'Unusable anchor {f}')
    while a and ix[a-1]==ix[a]-1 and ok[a-1]:
        a-=1
    while b+1<len(ix) and ix[b+1]==ix[b]+1 and ok[b+1]:
        b+=1
    return a,b

def different(i,j,boxes):
    x,y,w,h=boxes[i]
    a,b,c,d=boxes[j]
    return x+w<=a or a+c<=x or y+h<=b or b+d<=y

def vec(x):
    return np.asarray(x).round(4).tolist()

def robust(delta,drift,boxes,floor=1.0):
    lo=np.min(delta,axis=1)
    hi=np.max(delta,axis=1)
    threshold=np.maximum(floor,drift)
    found=np.flatnonzero((lo>threshold)|(hi<-threshold)).tolist()
    return found if any(different(i,j,boxes) for i,j in itertools.combinations(found,2)) else []

def contrast(delta,drift,boxes):
    return {'center':vec(delta[:,4]), 'min':vec(delta.min(1)), 'max':vec(delta.max(1)),
            'support':[robust(delta,drift,boxes,floor) for floor in (.5,1.,2.)]}

def assessment(first,seq,drift,boxes):
    # Look forward to the last three, and backward from the last to the previous three.
    final=np.median(seq[-3:],axis=0)
    threshold=np.maximum(1.,drift)
    span_end=np.ptp(seq[-3:],axis=0).max(1)
    within=(np.max(abs(seq-final),axis=2)<=threshold).all(axis=1)
    start=None
    if (span_end<=threshold).all() and len(seq)>=4:
        outside=np.flatnonzero(~within)
        start=int(first+outside[-1]+1) if outside.size else int(first)
    result={'toLast3':contrast(final-seq[0],drift,boxes),'tailRange':vec(span_end),
            'consistentFrom':start,'firstToLast':contrast(seq[-1]-seq[0],drift,boxes)}
    if len(seq)>=4:
        result['lastStep']=contrast(seq[-1]-np.median(seq[-4:-1],axis=0),drift,boxes)
    if len(seq)>=6:
        result['first3ToLast3']=contrast(final-np.median(seq[:3],axis=0),drift,boxes)
    # Secondary scan of all adjacent pairs. Split out small changes only in the sensitivity count.
    result['jumps']=[]
    result['jumpCounts']=[0,0,0]
    for index,delta in enumerate(np.diff(seq,axis=0)):
        test=contrast(delta,drift,boxes)
        for level,hits in enumerate(test['support']):
            result['jumpCounts'][level]+=int(bool(hits))
        if test['support'][1]:
            result['jumps'].append({'pair':[first+index,first+index+1],**test})
    return result

def summarize(k,d):
    panel=META[k]
    boxes=list(panel['regions'].values())
    stats={int(n):arr for n,arr in zip(d['fr'],d['q'])}
    ix=list(map(int,d['ix']))
    controls=np.asarray([np.abs(stats[b]-stats[a]) for a,b in refs(k)])
    drift=controls.max(axis=(0,2))
    # Independent comparison with recorded endpoint Y'. Historical means were rounded first.
    errors=[]
    for j in STEPS[k]:
        row=OLD[k]['steps'][j-1]
        i,e=row['frames']
        changes=stats[e][:,4,0]-stats[i][:,4,0]
        errors.extend(abs(changes[r]-row['change'][reg][3]) for r,reg in enumerate(panel['regions']))
    if max(errors)>.0061:
        raise ValueError('Recheck original endpoint measurements')
    checks={'pairs':refs(k),'maxY':vec(drift[:,0]),'maxRange':vec(drift[:,1]),
            'originalEndpointCount':len(errors),'maxYError':round(float(max(errors)),5)}
    firsts=[]
    found={}
    trial=[]
    for row,(j,v,f,t) in enumerate(anchors(k)):
        digits=d['dx'][row]
        word=d['wx'][row]
        if t=='path':
            old=[r for r in firsts if r['step']==j and r['digits'][0]<=f<=r['digits'][1]]
            if old:
                if len(old)!=1 or old[0]['value']!=v:
                    raise ValueError(f'Digit disagreement at {k} {f}')
                continue
        a,b=span(f,ix,digits>.982)
        if t=='path' and b-a<2:
            continue
        usable=word>.7
        if (k,j)==('duo',1):
            usable=usable & (np.asarray(ix)>=16)
        l,r=span(f,ix,(digits>.982)&usable)
        if r-l<2:
            raise ValueError('Not enough usable frames')
        alt=[span(f,ix,digits>threshold) for threshold in (.975,.987)]
        if any(s!=(a,b) for s in alt):
            trial.append([f,[[ix[i],ix[h]] for i,h in alt]])
        digit_boundaries=[round(float(digits[t]),5) if 0<=t<len(ix) else None for t in [a-1,b+1]]
        key=[n for n in ix[l:r+1] if str(n) in KEY[k]]
        mode=int((k,j)==('duo',6))
        seq=np.asarray([stats[n][:,:,mode] for n in ix[l:r+1]])
        item={'step':j,'control':panel['steps'][j-1]['control'],'metric':'range' if mode else 'Y',
              'value':v,'anchor':f,'kind':t,'digits':[ix[a],ix[b]],'reviewed':[ix[l],ix[r]],
              'wordX':[int(min(d['cx'][l:r+1])),int(max(d['cx'][l:r+1]))],
              'inMin':round(float(min(digits[a:b+1])),5),'nextOutside':digit_boundaries,
              'wordMin':round(float(min(word[l:r+1])),5),'key':key}
        item.update(assessment(ix[l],seq,drift[:,mode],boxes))
        if t=='zero' or t=='end':
            field='startSamples' if t=='zero' else 'endSamples'
            samples=panel['steps'][j-1][field]
            item['original']=samples
            item['outsideLabel']=[n for n in samples if not ix[l]<=n<=ix[r]]
            base=OLD[k]['steps'][j-1]['frames'][int(t=='end')]
            if not ix[l]<=base<=ix[r]:
                raise ValueError('Original reference frame outside simultaneous number and control')
            item['referenceFrame']=base
            item['referenceVsMedian']=contrast(stats[base][:,:,mode]-np.median(seq,axis=0),drift[:,mode],boxes)
            if any(not ix[a]<=n<=ix[b] for n in samples):
                raise ValueError(f'Original endpoint not covered {k} {f}')
            found[(j,t)]=item
        firsts.append(item)
    if len(found)!=2*len(STEPS[k]):
        raise ValueError('Incomplete endpoint set')
    trace=[]
    for n in ix:
        metric=int(k=='duo' and n>=306)
        trace.append([n]+vec(stats[n][:,4,metric]))
    return {'regions':list(panel['regions']),'fps':panel['fps'],'checks':checks,
            'changedWhenRechecked':trial,'intervals':sorted(firsts,key=lambda r:r['anchor']),'trace':trace}

def serialize(results):
    return json.dumps(results,ensure_ascii=False,separators=(',',':'),allow_nan=False)+'\n'

def validate(results):
    # Keep the denominator and the original control path explicit.
    items=[r for obj in results.values() for r in obj['intervals']]
    if sum(r['kind']=='zero' for r in items)!=16 or sum(r['kind']=='end' for r in items)!=16:
        raise ValueError('Original set of starts or ends changed')
    if sum(r['kind']!='path' for r in items)!=46:
        raise ValueError('Original set of panels changed')
    if sum(len(o['checks']['pairs']) for o in results.values())!=40:
        raise ValueError('Reference pair count changed')
    for obj in results.values():
        for row in obj['intervals']:
            a,b=row['digits']
            l,r=row['reviewed']
            if not a<=l<=row['anchor']<=r<=b:
                raise ValueError('Nested intervals inconsistent')
            if row['inMin']<=.982 or row['wordMin']<=.7:
                raise ValueError('Interval below threshold')
            if any(x is not None and x>.982 for x in row['nextOutside']):
                raise ValueError('Recheck interval boundary')
            if row['jumpCounts'][1]!=len(row['jumps']):
                raise ValueError('Jump count inconsistent')
            if any(not l<=p['pair'][0]<p['pair'][1]<=r for p in row['jumps']):
                raise ValueError('Jump outside interval')

def run(paths):
    results={}
    for k in STEPS:
        results[k]=summarize(k,collect(k,paths))
    validate(results)
    return results

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('directories',nargs='+',type=Path,help='Directories with the original silent clips named <feed_id>.mp4')
    ap.add_argument('--check',action='store_true',help='Compare numerical output against lag.json beside this script')
    args=ap.parse_args()
    results=run(args.directories)
    if args.check:
        if json.loads(serialize(results))!=read(HERE/'lag.json'):
            raise SystemExit('The measurements differ. Check the inputs and decoder.')
        print('Verified 5 clips, 16 controls, 46 original intervals and their sampled short transitions.')
    else:
        sys.stdout.write(serialize(results))

if __name__=='__main__':
    main()
