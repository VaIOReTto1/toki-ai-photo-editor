"""Compare two places within one held step, excluding shared pixels. No network."""
import argparse
from itertools import combinations
import json

from compare import HERE, read, state, adjusted_thresholds


def touches(left,right):
    # Panel boxes are [x,y,width,height], with ±1 pixel around each.
    x,y,w,h=left
    u,v,a,b=right
    return x-1<u+a+1 and u-1<x+w+1 and y-1<v+b+1 and v-1<y+h+1


def summarize(group):
    return {**dict(steps=len(group),pairs=sum(len(x['pairs']) for x in group)),
            **{name:[sum(sum(k==name for k in x['pairs'].values()) for x in group),
                     sum(name in x['pairs'].values() for x in group)]
               for name in ['spreadUncertain','bothWider','bothNarrower','opposite']}}


def calculate():
    info=read(HERE/'readings.json')
    keys=read(HERE/'keyframes.json')
    panels=read(HERE.parents[1]/'response/recordings/panels.json')
    limits=adjusted_thresholds(info,read(HERE/'hold_check.json'))
    assert info['fields'][:2]==['Y','spread']
    out,excluded=[],[]
    for clip,r in info['sources'].items():
        p=panels[clip]
        for n,step in enumerate(p['steps'],1):
            windows=[w for w in r['windows'] if w['step']==n]
            final=[w for w in windows if w['kind'] in ('end','endFull')]
            if not final:
                excluded.append([clip,n])
                continue
            assert len(final)==1
            a,b=windows[0],final[0]
            assert a['kind']=='base' and len(b['frames'])>=3
            keyframes=[int(f) for f in keys[clip] if a['frames'][0]<int(f)<=b['frames'][-1]]
            longStart=len(a['frames'])>=3 and (a['frames'][-1]-a['frames'][0])*5>=p['fps']
            signs={}
            for i,name in enumerate(r['regions']):
                signs[name]=[(1 if a['middle'][i][k]<b['middle'][i][k] else -1)
                             if state(a,b,i,k,limits[clip][i][k])=='separated' else 0 for k in (0,1)]
            pairs={}
            shared=[]
            for left,right in combinations(r['regions'],2):
                label=left+'/'+right
                if touches(p['regions'][left],p['regions'][right]):
                    shared.append(label)
                    continue
                y,s=signs[left]
                z,t=signs[right]
                tag='other'
                if y*z>0:
                    tag='spreadUncertain'  # One spread change or both remain uncertain.
                    if s*t<0:
                        tag='opposite'
                    elif s*t>0:
                        tag='bothWider' if s>0 else 'bothNarrower'
                pairs[label]=tag
            out.append(dict(clip=clip,step=n,control=step['control'],keyframes=keyframes,
                            longStart=longStart,signs=signs,pairs=pairs,shared=shared))
    safe=[x for x in out if not x['keyframes']]
    strict=[x for x in safe if x['longStart']]
    validation=[x for x in strict if x['clip'] not in ('hat','flower')]
    def recap(group):
        summary=summarize(group)
        summary['sameY']=[sum(sum(k!='other' for k in x['pairs'].values()) for x in group),
                          sum(any(k!='other' for k in x['pairs'].values()) for x in group)]
        summary['shared']=sum(len(x['shared']) for x in group)
        return summary
    return dict(all=recap(out),noKey=recap(safe),strict=recap(strict),
                remainingThree=recap(validation),excluded=excluded, steps=out)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--check',action='store_true')
    args=p.parse_args()
    result=calculate()
    if args.check:
        if read(HERE/'paired.json')!=result:
            raise ValueError('Differences in paired areas')
        print('Pair comparison matches.')
    else:
        print(json.dumps(result,ensure_ascii=False,separators=(',',':')))
