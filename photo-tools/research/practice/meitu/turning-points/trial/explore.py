"""Exploratory checks on the frozen sample. See checks.md for limits."""
import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
import subprocess
import numpy as np

from card import describe
from study import ARMS, HERE, answers, r, s, roster, check_previous
from score_trial import evaluate


def make(root, lab, work):
    proposals, hashes=answers(work)
    check_previous(work,lab)
    previous=r.dataset(root,lab)
    frozen=[v for v in previous if v['truth']]
    current=r.dataset(root,work,roster)
    assert evaluate(current,proposals,hashes,previous)==json.loads((HERE/'results.json').read_bytes())
    assert len(frozen)==297 and len(current)==300
    for v in frozen+current:
        before=r.load(root/v['file'])
        assert r.sha(before.tobytes())==v['pixels']
        card=dict(item.split('=') for item in describe(before).split('~'))
        vals=np.asarray([int(card[k]) for k in ('D','M','H','P05','P95')])
        v['start']=vals[:3]
        v['top']=vals[4]
        v['span']=vals[4]-vals[3]
    return frozen,current,proposals


def block(group):
    n=len(group)
    if n<5:return dict(n=n)
    detail={}
    for name in 'ac':
        e=[v['eval'][name]for v in group]
        detail[name]=dict(means=[np.mean([z[k]for z in e])for k in ('pair','overall','bias')],
                          targets=np.mean([z['y']for z in e],0),
                          offsets=np.mean([z['offset']for z in e],0))
    return dict(n=n,by=Counter(v['group']for v in group),
        origin=np.mean([v['start']for v in group],0),
        reference=np.mean([np.mean([a['y'] for a in v['truth']],0) for v in group],0),**detail)


def bins(previous,sample,key):
    lim=np.quantile([v[key]for v in previous],[1/3,2/3])
    cat=np.digitize([v[key]for v in sample],lim,right=True)
    parts=[block([v for v,i in zip(sample,cat)if i==k])for k in range(3)]
    assert sum(o['n']for o in parts)==len(sample)
    return dict(edges=lim,rows=parts)


def groupings(prev,cur):
    result={}
    for tag in ('all',*s.SCENES):
        a,b=[[v for v in part if tag=='all'or v['group']==tag]for part in (prev,cur)]
        def sign(v,k):
            return int(s.direction(v['eval']['c'][k]-v['eval']['a'][k],1e-8))
        decisions=defaultdict(list)
        for v in b:
            ix,iy=sign(v,'pair'),sign(v,'overall')
            key='tie' if ix*iy==0 else ('both' if iy<0 else 'relation') if ix<0 else ('shift' if iy<0 else 'neither')
            decisions[key].append(v)
        result[tag]=dict(ranges={k:bins(a,b,k)for k in ('top','span')},
                         changes={t:block(a)for t,a in decisions.items()})
    return result


def colours(data, prop):
    # Equal input weight even if versions disagree. Each colour axis is considered on its own.
    out={}
    for channel,name in enumerate(('warmth','chroma')):
        votes=np.zeros((3,3))
        judged={(k,mode):np.zeros((3,3)) for k in ARMS for mode in ('nonzero','matched','all')}
        for v in data:
            arr=np.stack([t['c'] for t in v['truth']])[:,channel::2]
            for i,j in s.direction(arr,2):
                w=1/len(arr)
                votes[i+1,j+1]+=w
                for k in ARMS:
                    g=prop[k][v['slot']]['c'][channel]
                    judged[k,'all'][i+1,g+1]+=w
                    if i==j:
                        judged[k,'matched'][i+1,g+1]+=w
                        if i!=0:judged[k,'nonzero'][i+1,g+1]+=w
        assert np.isclose(votes.sum(),len(data))
        out[name]=dict(table=votes,rating={m:{k:judged[k,m] for k in ARMS}
                                 for m in ('nonzero','matched','all')})
    return out


def actions(data, prop):
    names={k:[{n[1:]:v for n,v in prop[k][q['slot']]['fields']}for q in data] for k in ARMS}
    # Use JS helper directly. It reports potential co-movement, not invalid combinations.
    js="""
    const {inspectEffects}=require('../../../../../phone/meitu-effects.cjs')
    const props=JSON.parse(require('node:fs').readFileSync(0,'utf8'))
    console.log(JSON.stringify(Object.fromEntries(Object.entries(props).map(([arm,rows])=>
        [arm,rows.map(x=>inspectEffects(x).interactions.map(t=>t.names.join('/')))]))))
    """
    alerts=json.loads(subprocess.check_output(['node','-e',js],input=json.dumps(names).encode(),cwd=HERE))
    out={}
    for k,fields in names.items():
        moved=Counter()
        patterns=Counter()
        sizes=defaultdict(list)
        for q,d,notes in zip(data,fields,alerts[k],strict=True):
            y=prop[k][q['slot']]['y']
            f=y[2]-y[0]
            if not d:
                moved['none']+=1
                if any(y):moved['zeroButMove']+=1
            elif all(a in ('色温','色调','饱和度')or a.startswith(('HSL-色相-','HSL-饱和度-'))for a in d):
                moved['onlyColour']+=1
                if max(map(abs,y))>6:moved['colourButMove']+=1
            if any(a in d for a in ('亮度','曝光','光感')):moved['global']+=1
            if d.get('暗部',0)>0 and d.get('高光',0)<0:
                moved['close']+=1
                if f>6:moved['closeButExpand']+=1
            if d.get('暗部',0)<0 and d.get('高光',0)>0:
                moved['expand']+=1
                if f< -6:moved['expandButClose']+=1
            if notes:moved['alerted']+=1
            if len(notes)>=2:moved['several']+=1
            moved['alertCount']+=len(notes)
            patterns.update(sorted(set(notes)))
            for a,n in d.items():sizes[('+' if n>0 else '-')+a].append(abs(n))
        out[k]=dict(n=len(fields),counts=moved,alerts=dict(patterns.most_common(12)),
            lengths=Counter(len(d)for d in fields),
            magnitudes={a:[len(v),*np.quantile(v,[.1,.5,.9])]for a,v in sorted(sizes.items())if len(v)>=8})
    return out

def opinion(work,data):
    from visual import ballots
    frozen=json.loads((HERE/'pictures.json').read_text())
    votes,sha=ballots(work)
    assert frozen['forms']==sha
    table={}
    for tag in ('all',*s.SCENES):
        bins=defaultdict(list)
        for row in data:
            if tag!='all' and row['group']!=tag:continue
            u,v=[votes[z][row['slot']]['picks']for z in 'uv']
            if len(u)==1 and u==v:
                bins['unchanged' if u==(0,) else 'processed'].append(row)
            else:
                bins['other'].append(row)
        table[tag]={}
        for k,a in bins.items():
            item=block(a)
            if len(a)>=5:
                item['bTargets']=np.mean([v['eval']['b']['y']for v in a],0)
                if k=='processed':
                    item['selected']=np.mean([v['truth'][votes['u'][v['slot']]['picks'][0]-1]['y']for v in a],0)
            table[tag][k]=item
    return table


def collect(root,lab,work,with_visual=True):
    old,cur,prop=make(root,lab,work)
    check={g:colours([a for a in cur if g=='all'or a['group']==g],prop)
           for g in ('all',*s.SCENES)}
    out=dict(byLight=groupings(old,cur),colours=check,actions=actions(cur,prop))
    if with_visual:
        out['look']=opinion(work,cur)
    return s.clean(out)


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    for key in ('root','previous','work'):
        cli.add_argument(key,type=Path)
    cli.add_argument('--without-visual',action='store_true')
    cli.add_argument('--check',action='store_true')
    args=cli.parse_args()
    obj=collect(args.root,args.previous,args.work,not args.without_visual)
    if args.check:
        assert obj==json.loads((HERE/'breakdown.json').read_bytes())
        print('Checked all exploratory diagnostics with fixed inputs.')
    else:
        print(json.dumps(obj,ensure_ascii=False,allow_nan=False,separators=(',',':')))
