"""Descriptive checks from the frozen study. These never determine the primary outcomes."""
from collections import Counter,defaultdict
from itertools import combinations
import json
from statistics import mean
import verify
from verify import ROOT,lines,unique,position

def relation(a,b):
    return 'equal'if a==b else ('up'if a>b else 'down')

def compare(a,b):
    return 'W'if a<b else 'L'if a>b else 'T'

def ranking(v):
    order,labels=v['order'],v['at']
    positions={}
    i=0
    for j,symbol in enumerate(labels[::2]):
        if j>0 and labels[2*j-1]=='>':i+=1
        positions[order['XYZ'.index(symbol)]]=i
    assert set(positions)==set('OAB')
    return positions

def best(t):
    top=[k for k in t if not t[k]]
    return top[0]if len(top)==1 else 'T'

def score(t,k):
    return sum(1 if t[k]<t[x] else .5 if t[k]==t[x] else 0 for x in 'OAB' if x!=k)/2

def compact(items):
    totals=Counter(r['outcome']for r in items)
    return {'n':sum(totals.values()),'win':totals['W'],'loss':totals['L'],
            'net':totals['W']-totals['L'],'split':totals['split'],'tie':totals['T'],'reject':totals['R'],
            'unchanged':totals['same']+totals['display']}

def splitby(items,fn):
    groups=defaultdict(list)
    for r in items:groups[fn(r)].append(r)
    return {k:compact(group)for k,group in sorted(groups.items())}

def switch(d):
    x,y=d['initial'],d['selected']
    if x==y:return 'keep'
    if x=='O':return 'fromOriginal'
    if y=='O':return 'toOriginal'
    return 'changedEdit'

def check_observations(db):
    records=unique(lines('observations'),lambda q:q['id'])
    assert list(records)==list(db['data'])
    for i,r in records.items():
        a=db['authors'][i]
        opts=a['options']
        assert set(r['counts'])=={'target','reference','protect'}
        assert set(r['observations'])==set('OAB')
        assert set(r['trials'])=={k for k in 'OAB' if 'attempt'in db['local'].get((i,k),{})}
        keys={**r['counts'],'all':a['width']*a['height']}
        for v in list(r['observations'].values())+list(r['trials'].values()):
            assert set(v)==set(keys)
            for name,count in keys.items():
                z=v[name]
                assert count>0
                assert 0<=z['zero']<=count and 0<=z['full']<=count
                assert 0<=z['span']<=255 and 0<=z['Y']<=255
                assert -255<=z['rb']<=255 and -255<=z['green']<=255
                low,mid,high=z['range']if name=='all'else(z['lo'],z['mid'],z['hi'])
                assert 0<=low<=mid<=high<=255
        for k in 'AB':
            imp=opts[k]['steps'][0]['impact']
            measured=r['observations'][k]['all']['Y']-r['observations']['O']['all']['Y']
            assert abs(measured-imp['avgYOnChanged']*imp['changed']/keys['all'])<.003
    return records

def selector(db,mode,ident):
    if mode=='O':return 'O'
    return db['choices'][ident][mode]

def rank_report(db,rankings):
    report={}
    top=Counter()
    for x,y in rankings.values():
        p,q=best(x),best(y)
        if 'T'in (p,q):top['tieInAtLeastOne']+=1
        elif p==q:top['sameTop']+=1
        else:top['disagree']+=1
    for method in 'OPHD':
        totals=Counter()
        amounts=[]
        for i,views in rankings.items():
            k=selector(db,method,i)
            a,b=views
            totals['bothTop']+=int(best(a)==best(b)==k)
            totals['bothInclude']+=int(a[k]==b[k]==0)
            totals['bothOther']+=int(best(a)==best(b)and best(a)not in ('T',k))
            totals['bothLast']+=int(all(all(v[key]<v[k]for key in 'OAB'if key!=k)for v in views))
            amounts.append(mean(score(v,k)for v in views))
        report[method]={**totals,'n':len(amounts),'mean':mean(amounts)}
    for x,y in combinations('OPHD',2):
        diffs=Counter()
        for i,views in rankings.items():
            xs,ys=[mean(score(v,selector(db,m,i))for v in views)for m in (x,y)]
            diffs[relation(ys,xs)]+=1
        report[x+y]=dict(diffs)
    return {'top':dict(top),'methods':report}

def anchor(views,choice):
    """Use the two independent rankings, including ties. No new outcome test."""
    a,b=views
    def versus(k):
        if k=='O':return 'kept'
        x,y=compare(a[k],a['O']),compare(b[k],b['O'])
        return x if x==y else 'split'
    accepted=[k for k in 'AB'if versus(k)=='W']
    worse=all(versus(k)=='L'for k in 'AB')
    flags={'bothBelow':worse,'opportunity':bool(accepted)}
    for m in 'PHD':
        item=versus(choice[m])
        flags[m]=dict(result=item,miss=bool(accepted) and item!='W',
                      avoidable=item=='L' and bool(accepted),twoPoor=item=='L' and worse)
    return flags

def against_original(db,rankings):
    data={i:anchor(v,db['choices'][i]) for i,v in rankings.items()}
    def report(items):
        summary=dict(n=len(items),opportunity=sum(x['opportunity']for x in items),
                     bothBelow=sum(x['bothBelow'] for x in items))
        for m in 'PHD':
            totals=Counter(x[m]['result'] for x in items)
            row={k:totals[k]for k in ['kept','W','L','T','split']}
            assert sum(row.values())==summary['n']
            row.update({k:sum(q[m][k] for q in items)for k in ('miss','avoidable','twoPoor')})
            assert row['W']+row['miss']==summary['opportunity']
            assert row['L']>=row['avoidable']+row['twoPoor']
            summary[m]=row
        return summary
    return {'all':report(list(data.values())),**{g:report([q for i,q in data.items()if db['data'][i]['group']==g])
            for g in ('scene','portrait','mobile')}}

def selector_support(db,rankings):
    """Raw C choices and independent R ranks. Keep fallback distinct from endorsement."""
    counts={k:Counter(n=0,bothTop=0,bothInclude=0,bothOther=0)
            for k in ('duplicate','hasTie','different','sameInitial','changedAgree','unanimous')}
    for i,(a,b) in rankings.items():
        x,y=map(position,db['choose'][i])
        s=db['choices'][i]
        k=s['D']
        if s['duplicate']:group='duplicate'
        elif 'T' in (x,y):group='hasTie'
        elif x!=y:group='different'
        elif x==s['P']:group='sameInitial'
        else:group='changedAgree'
        totals=counts[group]
        totals['n']+=1
        totals['bothTop']+=int(best(a)==best(b)==k)
        totals['bothInclude']+=int(a[k]==b[k]==0)
        totals['bothOther']+=int(best(a)==best(b) and best(a)not in ('T',k))
    for k in ['sameInitial','changedAgree']:counts['unanimous'].update(counts[k])
    assert sum(t['n'] for k,t in counts.items()if k!='unanimous')==len(rankings)
    return {k:dict(t)for k,t in counts.items()}

def layout_check(pairs):
    def where(o):return o['page'],o['line']
    return dict(n=len(pairs),sameLine=sum(a['line']==b['line']for a,b in pairs),
                sameSlot=sum(where(a)==where(b)for a,b in pairs),
                sameCenter=sum(a['order'][1]==b['order'][1]for a,b in pairs))

def position_switch(reads):
    # Every C pair moves all three candidates. Within one source the three
    # versions each traverse one distinct pair of screen slots.
    pairs={k:Counter(n=0,tie=0,both=0,firstOnly=0,lastOnly=0,neither=0) for k in ('01','02','12')}
    for x,y in reads:
        keys=set()
        for k in 'OAB':
            low,high=sorted((v['order'].index(k),position(v)) for v in (x,y))
            code=f'{low[0]}{high[0]}'
            assert code in pairs and code not in keys
            keys.add(code)
            q=pairs[code]
            q['n']+=1
            if 'T' in (low[1],high[1]):q['tie']+=1
            elif low[1]==high[1]==k:q['both']+=1
            elif low[1]==k:q['firstOnly']+=1
            elif high[1]==k:q['lastOnly']+=1
            else:q['neither']+=1
    return {k:dict(q) for k,q in pairs.items()}

def judgments(db):
    counts={};readers={};layouts={}
    for k,d in [('author', [(a['initial'],a['self'])for a in db['authors'].values()]),
                ('choose',list(db['choose'].values())),('rank',list(db['rank'].values()))]:
        layouts[k]=layout_check(d)
        answer=Counter()
        for x,y in d:
            if k=='rank':
                a,b=best(ranking(x)),best(ranking(y))
            else:
                a=x['at']if k=='author'else position(x)
                b=position(y)
            if a==b=='T':answer['bothTie']+=1
            elif a=='T'or b=='T':answer['oneTie']+=1
            elif a==b:answer['sameChoice']+=1
            else:answer['different']+=1
        counts[k]=dict(answer)
        readers[k]=[dict(Counter(o[j]['at'] if k!='rank' else (o[j]['at'][0] if o[j]['at'][1]=='>' else 'T') for o in d)) for j in [0,1]]
    for k in 'uf':
        votes=[v for (key,_),v in db['votes'].items()if key.startswith(k)]
        readers[k]=[dict(Counter(v['at']for v in votes if v['round']==z))for z in (1,2)]
        answers=Counter()
        for (key,n),v in db['votes'].items():
            if not key.startswith(k) or n!=1:continue
            x,y=v['at'],db['votes'][key,2]['at']
            if x==y and x in 'AB':answers['bothLeft'if x=='A'else'bothRight']+=1
            elif x in 'AB' and y in 'AB':answers['sameImage']+=1
            elif x==y:answers[x]+=1
            else:answers['nonBinaryDisagreement']+=1
        counts[k]=dict(answers)
    return {'agreement':counts,'byPosition':readers,'layouts':layouts}

def outcome_given_rank(rows,views):
    groups=defaultdict(list)
    third=Counter()
    decisions=Counter()
    for q in rows:
        if q['ticket']is None:continue
        a,b=views[q['id']]
        x,y=q['initial'],q['selected']
        remaining=next(k for k in 'OAB'if k not in (x,y))
        v,p=compare(a[y],a[x]),compare(b[y],b[x])
        key=v if v==p else 'disagree'
        groups[key].append(q)
        if q['outcome']in ('W','L'):
            if best(a)==best(b)==remaining:third['bothPreferThird']+=1
            if best(a)==remaining or best(b)==remaining:third['oneOrBothThird']+=1
            third['decided']+=1
            decisions['confirm' if key==q['outcome']else 'reverse' if key in 'WL' else 'unresolved']+=1
    return {'pairByRank':{k:compact(g)for k,g in groups.items()},'outside':dict(third),'consistency':dict(decisions)}

def local_status(q):
    return 'none' if not q.get('attempt')else ('kept'if q['pick']=='L'else 'reverted')

def cross_stage(db,baselines,finished):
    keys={r['id']:r for r in finished}
    swaps=defaultdict(Counter)
    matrix=defaultdict(Counter)
    reasons=defaultdict(list)
    for r in baselines:
        if not r['ticket']: continue
        i=r['id']
        f=keys[i]
        pair=[r['initial'],r['selected']]
        statuses=[local_status(db['local'][i,k])for k in pair]
        reasons['/'.join(statuses)].append(f)
        eq=[db['finals'][i,k][0]==db['authors'][i]['options'][k]['pixels']for k in pair]
        group='samePair'if all(eq)else 'bothChanged'if not any(eq)else 'oneChanged'
        b,v=r['outcome'],f['outcome']
        matrix[group][b+'/'+v]+=1
        tally=swaps[group]
        tally['n']+=1;tally['sameVerdict']+=int(b==v)
        tally['baseNet']+=(b=='W')-(b=='L')
        tally['finalNet']+=(v=='W')-(v=='L')
        if b in ('W','L')and v in ('W','L'):
            tally['bothClear']+=1
            tally['opposite']+=int(b!=v)
    return dict(byPair={k:dict(x)for k,x in swaps.items()},
                verdicts={k:dict(x)for k,x in matrix.items()},
                local={k:compact(x)for k,x in reasons.items()})

def movement(obs,r,key):
    def values(k):
        q=obs[r['id']]['observations'][k]
        if key=='median':return q['all']['range'][1]
        if key=='span':return q['all']['span']
        if key=='warm':return q['all']['rb']
        if key=='near':return abs(q['target']['Y']-q['reference']['Y'])
        if key=='protect':return q['protect']['gap']
        if key=='target':return q['target']['Y']
        raise ValueError(key)
    a,b=map(values,(r['initial'],r['selected']))
    return b-a if None not in (a,b)else None

def measurements(obs,base):
    items=[r for r in base if r['ticket']]
    metrics={}
    for name in ['median','span','warm','near','protect','target']:
        def arrow(r):
            d=movement(obs,r,name)
            return 'unknown'if d is None else relation(d,0)
        metrics[name]=splitby(items,arrow)
    return metrics

def overview(db,obs):
    votes=db['votes']
    originals=db['data']
    picked=db['choices']
    def sample(r):return originals[r['id']]['group']
    def conf(r):return db['authors'][r['id']]['initial']['conf']
    rank={i:list(map(ranking,views))for i,views in db['rank'].items()}
    summary={'ratings':rank_report(db,rank),'readers':judgments(db),
             'positionSwitch':position_switch(db['choose'].values()),
             'selectorSupport':selector_support(db,rank),
             'anchor':against_original(db,rank),
             'local':dict(Counter(local_status(q)for q in db['local'].values())),
             'originalCount':{m:sum(q[m]=='O'for q in picked.values())for m in 'PHD'},
             'sameAll':sum(v['P']==v['H']==v['D']for v in picked.values()),
             'sameRevisitDifferentInitial':sum(v['P']!=v['H']==v['D']for v in picked.values())}
    for mode in 'HD':
        base,final=[[q for q in db['rows']if q['mode']==mode and q['stage']==s]for s in ('base','final')]
        def agree(r):
            q=picked[r['id']]
            if q['P']==q[mode]:return 'unchanged'
            if q['D']==q['H']:return 'sameChange'
            return 'onlyOne'if q['P']in(q['D'],q['H'])else 'allDifferent'
        def secondconf(r):
            i=r['id']
            if mode=='H':return db['authors'][i]['self']['conf']
            return min((o['conf']for o in db['choose'][i]),key='低中高'.index)
        def slices(items):
            return dict(source=splitby(items,sample),kind=splitby(items,switch),first=splitby(items,conf),
                        revisit=splitby(items,secondconf),changes=splitby(items,agree),
                        sourceType=splitby(items,lambda r:originals[r['id']]['pool']),
                        perBlock=splitby(items,lambda r:str(r['cell'])))
        summary[mode]=dict(base=slices(base),final=slices(final),
            stages=cross_stage(db,base,final),direction=measurements(obs,base),
            third=outcome_given_rank(base,rank))
        for rows,stage in [(base,'base'),(final,'final')]:
            totals=db['primary'][mode+'-'+stage]
            for groups in summary[mode][stage].values():
                assert sum(q['net']for q in groups.values())==totals['net']
                assert sum(q['n']for q in groups.values())==600
    return summary

def emit(name,value,check):
    path=ROOT/name
    text=json.dumps(value,ensure_ascii=False,indent=2)+'\n'if name.endswith('.json')else ''.join(
          json.dumps(v,ensure_ascii=False,separators=(',',':'))+'\n'for v in value)
    if check or path.exists():
        assert path.read_text(encoding='utf8')==text, name
    else:
        with path.open('x',encoding='utf8')as f:f.write(text)

def run(check=False,main=False):
    data=verify.load('main'if main else 'full')
    emit('results.json',data['primary'],check)
    emit('outcomes.jsonl',data['rows'],check)
    for mode,q in data['primary'].items():
        print(mode, q['w'],q['l'],q['net'],q['pHolm'],q['decision'])
    if not main:
        obs=check_observations(data)
        report=overview(data,obs)
        emit('secondary.json',report,check)
        print('Checked',len(obs),'meter records and',sum(report['local'].values()),'local decisions')

if __name__=='__main__':
    import argparse
    ap=argparse.ArgumentParser()
    ap.add_argument('--check',action='store_true')
    ap.add_argument('--main',action='store_true')
    args=ap.parse_args()
    run(args.check,args.main)
