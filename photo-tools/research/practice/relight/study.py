"""The second experiment shares measurement definitions, but has a separate outcome."""
from collections import Counter,defaultdict
from pathlib import Path
import json,sys
ROOT=Path(__file__).resolve().parent
BLIND=ROOT.parent/'blind'
sys.path.insert(0,str(BLIND))
from score import read_tsv, sign_test, wilson, by_cluster, normalize, evaluate, number
from audit import obj,lines,digest,valid,check_entry
from tone import global_summary
from diagnostics import volume

def design_check(root=ROOT):
    plan=obj(root/'design.json')
    versions=plan['files']
    for f in ['inputs.tsv','protocol.md']:
        assert digest((root/f).read_bytes())==versions[f]
    assert digest((BLIND/'replay.cjs').read_bytes())==versions['replay.cjs']
    texts={}
    for n in ['job-common.md','brief-V.md','brief-B.md']:
        texts[n]=(root/'instructions'/(n+'.txt')).read_bytes()
        assert digest(texts[n])==versions[n]
    assert texts['brief-B.md']==(BLIND/'instructions'/'brief-B.md.txt').read_bytes()
    pop=read_tsv(root/'inputs.tsv')
    assert [r['id']for r in pop]==[f'R{i:03}' for i in range(1,181)]
    prior=read_tsv(BLIND/'inputs.tsv')
    for k in ['grid','sid']:
        vals={r[k]for r in pop}
        assert len(vals)==180 and not vals.intersection(r[k]for r in prior)
    assert all(valid(r['grid'])for r in pop)
    assert digest(''.join(r['grid']+'\n' for r in pop).encode())=='28084975df1ce0462250e57439e15768b5989345b2719bdfa0ac4f05e4c616af'
    assert Counter(r['pool']for r in pop if r['group']=='mobile')=={'daylight':18,'indoor':18,'sunset/sunrise':15,'night':9}
    assert sorted(Counter(r['pool']for r in pop if r['group']=='scene').values())==[10]*9
    for c in range(1,11):
        sub=[r for r in pop if r['cell']==str(c)]
        assert Counter(r['group']for r in sub)=={'portrait':3,'scene':9,'mobile':6}
        for a in 'BV':
            guide=plan['groups'][str(c)][a]
            assert sorted(guide['order'])==sorted(r['id']for r in sub)
            assert guide['brief']==digest(texts[f'brief-{a}.md']+b'\n'+texts['job-common.md'])
    return plan,pop

def entries(root=ROOT):
    plan,pop=design_check(root)
    receipts=obj(root/'entries'/'receipts.json')
    assert receipts['runtime']['engine']==plan['files']['proof.cjs']
    assert receipts['runtime']['recorder']==plan['files']['trace.cjs']
    sessions=receipts['sessions']
    chains=[d for r in sessions for d in r['chain']]
    assert len(sessions)==20 and len(set(chains))==240 and all(valid(d)for d in chains)
    assert all(len(r['chain'])==len(r['at'])==12 and sorted(r['at'])==r['at']for r in sessions)
    records={}
    for c in range(1,11):
        rows=lines(root/'entries'/f'{c:02}.jsonl')
        assert len(rows)==36
        for a in 'BV':
            assert sum(r['mode']==a and r['cell']==c for r in sessions)==1
            arm=[r for r in rows if r['mode']==a]
            assert [r['id']for r in arm]==plan['groups'][str(c)][a]['order']
            for j,r in enumerate(arm,1):
                assert r['position']==j and r['cell']==c
                # In this study BOTH treatments use the ordinary two-option engine.
                check_entry(dict(r,mode='B'))
                records[r['id'],a]=r
    assert len(records)==360 and len({r['source']for r in records.values()})==180
    for r in pop:
        assert all(records[r['id'],'B'][k]==records[r['id'],'V'][k]for k in ['source','width','height'])
    return records

def decode(v):
    q=v['choice']
    a=v['left']
    assert a in ('V','B')and q in ('A','B','T','O')
    return a if q=='A'else ('B' if a=='V' else 'V')if q=='B'else q

def tally(values):
    freq=Counter(values)
    keys=('V','B','O','T','same','split')
    assert set(freq)<=set(keys)
    v,b=freq['V'],freq['B']
    n=sum(freq.values())
    return dict(n=n,**{k:freq[k]for k in keys},net=v-b,netShare=number((v-b)/n)if n else None,
        decisive=v+b,vShareOfDecisive=number(v/(v+b))if v+b else None)

def metrics(cases):
    assert len(cases)==len({r['id']for r in cases})==180
    main=tally(c['primary']for c in cases)
    cells={str(k):tally(c['primary']for c in cases if c['cell']==k)for k in range(1,11)}
    assert all(x['n']==18 for x in cells.values())
    v,b=main['V'],main['B']
    p=sign_test(v,b)
    nets=[x['net']for x in cells.values()]
    flip=by_cluster(nets)
    decision='inconclusive'
    if p is not None and p<.05 and flip<.05:
        decision='improved'if v>b else 'declined'
    main.update(signP=p,flipP=flip,wilson=wilson(v,b),decision=decision)
    return dict(primary=main,cells=cells,omitOneCellNet=[sum(nets)-z for z in nets],
        group={g:tally(c['primary']for c in cases if c['group']==g)for g in ['portrait','scene','mobile']},
        eachRound=[tally('same'if c['same']else c['normalized'][j]for c in cases) for j in range(3)],
        positions=[dict(Counter(c['positions'][j]for c in cases)) for j in range(3)],
        disagreementVB=sum(set(c['normalized'][:2])=={'V','B'} and not c['same']for c in cases),
        majority=tally(c['majority']for c in cases))

def check_panels(sheets,votes,records):
    assert len(sheets)==len({s['sha']for s in sheets})==90
    slots={(int(r['round']),int(r['session']),int(r['n'])):r for r in votes}
    assert len(slots)==540
    touched=set()
    for s in sheets:
        assert valid(s['sha']) and len(s['images'])==6
        for j,cell in enumerate(s['images'],1):
            n=(s['page']-1)*6+j
            k=s['round'],s['session'],n
            assert k not in touched
            touched.add(k)
            v=slots[k]
            i,a=v['id'],v['left']
            b='V'if a=='B'else 'B'
            assert cell==dict(n=n,order=[records[i,a]['source'],records[i,a]['final']['pixels'],records[i,b]['final']['pixels']])
    assert touched==set(slots)

def calculate(root=ROOT):
    records=entries(root)
    pop=read_tsv(root/'inputs.tsv')
    prior={r['id']:r for r in pop}
    ballots=read_tsv(root/'choices.tsv')
    assert len(ballots)==540
    check_panels(obj(root/'entries'/'panels.json'),ballots,records)
    assert digest(''.join('\t'.join(v[key]for key in ('round','session','n','id','left'))+'\n'
        for v in ballots).encode())==(root/'assignment.txt').read_text().strip()
    sessions=defaultdict(list)
    choices=defaultdict(list)
    for v in ballots:
        assert len(v['reason'])>=25 and v['confidence']in ('高','中','低')
        sessions[int(v['round']),int(v['session'])].append(v)
        choices[v['id']].append(v)
    for k in range(1,4):
        for g in range(1,4):
            subset=sessions[k,g]
            assert [int(v['n'])for v in subset]==list(range(1,61))
            assert len({v['id']for v in subset})==60
            counter=Counter((prior[r['id']]['cell'],r['left'])for r in subset)
            assert counter=={(str(c),a):3 for c in range(1,11) for a in 'BV'}
        assert Counter(prior[r['id']]['group']for r in ballots if int(r['round'])==k and r['left']=='V')=={'portrait':15,'scene':45,'mobile':30}
    cases=[]
    for p in pop:
        i=p['id']
        vv=choices[i]
        assert [v['round']for v in vv]==['1','2','3'] and vv[0]['left']!=vv[1]['left']
        eq=[m for m in 'BV' if records[i,m]['final']['pixels']==records[i,m]['source']]
        same=records[i,'V']['final']['pixels']==records[i,'B']['final']['pixels']
        outcomes=[decode(v)for v in vv]
        cases.append(dict(id=i,group=p['group'],cell=int(p['cell']),pool=p['pool'],
            positions=[v['choice']for v in vv],same=same,equals=eq,normalized=[normalize(v,eq)for v in outcomes],
            primary=evaluate(outcomes[:2],eq,same),majority=evaluate(outcomes,eq,same)))
    rep=metrics(cases)
    rep['baseLevels']=global_summary(records,cases,'V')
    rep['volume']={m:volume([r for (i,a),r in records.items()if a==m])for m in 'BV'}
    assert all(rep['volume'][a]['fromCross']==0 for a in 'BV')
    return rep,cases

def verify(root=ROOT):
    report,cases=calculate(root)
    assert obj(root/'report.json')==report and lines(root/'cases.jsonl')==cases
    print('Checked the separate 180-input comparison, 360 sealed decisions, 540 votes and 90 layouts.')
    print(report['primary'])

if __name__=='__main__':
    if '--design' in sys.argv:
        design_check()
        print('180 disjoint inputs, 20 assigned instructions and two candidate budgets checked.')
    else:
        verify()
