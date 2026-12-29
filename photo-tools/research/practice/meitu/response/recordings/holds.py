#!/usr/bin/env python3
"""Measure same-reading intervals on the original silent tutorials. No image outputs."""
import argparse
from copy import deepcopy
import json
from pathlib import Path
from statistics import median

from measure import HERE, measure, summarize
from windows import units


def assemble(key, source, windows):
    """Count only the windows already established in the prior frame review."""
    hold = []
    for index, step in enumerate(source['steps'], 1):
        matches = [w for w in windows if w['key']==key and w['step']==index]
        entries = [(v, 'sample', list(ix)) for v,ix in step.get('windows',[])]
        end = step['endSamples']
        if step['lastReading']=='held':
            entries.append((step['path'][-1][1], 'end', end))
        for q in matches:
            assert q['control']==step['control']
            ids=list(range(q['first'], q['last']+1))
            if set(ids) & set(end):
                assert set(end) <= set(ids) and step['path'][-1][1]==q['value']
                entries.remove((q['value'],'end',end))
                entries.append((q['value'],'endFull',ids))
            else:
                entries.append((q['value'],'full',ids))
        seen=set()
        for v,src,ix in sorted(entries,key=lambda x:x[2][0]):
            assert v and len(set(ix))>=3 and (max(ix)-min(ix))*5>=source['fps']
            assert ix==sorted(set(ix)) and not seen.intersection(ix)
            seen.update(ix)
            assert all(a not in ix or b==v for a,b in step['path'])
            hold.append((index,v,src,ix))
    return hold


def describe(vec):
    t=list(zip(*vec))
    return [[round(z,3) for z in (median(axis), min(axis), max(axis),
                                  median(axis[len(axis)//2:]),axis[-1])] for axis in t]


def series(key,source,windows,video,prior):
    holds=assemble(key,source,windows)
    cfg=deepcopy(source)
    for i,v,_,ix in holds:
        cfg['steps'][i-1].setdefault('windows',[]).append([v,ix])
    data=measure(video.resolve(),cfg)
    if summarize(source,data)!=prior:
        raise ValueError(key+' no longer matches the original frame sampling')
    observations=[]
    for index,step in enumerate(source['steps'],1):
        groups=[x for x in holds if x[0]==index]
        if not groups:
            continue
        ref=step['path'][0][0]
        def stats(frames):
            return {k:describe([[a-b for a,b in zip(units(data[n][k]),units(data[ref][k]))]
                                for n in frames]) for k in source['regions']}
        observations.append(dict(step=index,control=step['control'],zero=ref,
              anchor={k:[round(z,5) for z in units(data[ref][k])] for k in source['regions']},
              base=stats(step['startSamples']),holds=[
                 dict(value=v,kind=src,frames=ix,regions=stats(ix)) for _,v,src,ix in groups]))
    return observations


def main():
    def read(name):
        return json.loads((HERE/(name+'.json')).read_text(encoding='utf-8'))
    panels,windows,prior=read('panels'),read('windows'),read('results')
    p=argparse.ArgumentParser(description=__doc__)
    for k in panels:
        p.add_argument('--'+k, type=Path)
    p.add_argument('--check',action='store_true')
    a=p.parse_args()
    info={k:series(k,s,windows,getattr(a,k),prior[k]) for k,s in panels.items() if getattr(a,k)}
    if not info:
        p.error('Specify a local silent tutorial file')
    if a.check:
        saved=read('holds')
        for k,records in info.items():
            if saved[k]!=records:
                raise ValueError('Different stable interval in '+k)
            print(k,len(records),'steps,',sum(len(t['holds']) for t in records),'intervals')
    else:
        print(json.dumps(info,ensure_ascii=False,separators=(',',':')))


if __name__=='__main__':
    main()
