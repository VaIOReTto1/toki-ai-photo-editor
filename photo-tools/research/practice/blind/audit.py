"""Consistency checks for the released text logs, without access to image data."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import re

from score import ROOT, read_tsv, calculate

def digest(buf):
    return sha256(buf).hexdigest()

def valid(x):
    return bool(re.fullmatch(r'[a-f0-9]{64}',x))

def lines(f):
    return [json.loads(s)for s in f.read_text(encoding='utf-8').splitlines()]

def obj(f):
    return json.loads(f.read_text(encoding='utf-8'))

def pretest(root):
    design=obj(root/'design.json')
    checks=design['files']
    # The historical run used the versions in the pre-registration commit.
    for name in ['protocol.md','inputs.tsv','replay.cjs']:
        assert digest((root/name).read_bytes())==checks[name],name
    guides={}
    for name in ['job-common.md','brief-B.md','brief-U.md']:
        guides[name]=(root/'instructions'/(name+'.txt')).read_bytes()
        assert digest(guides[name])==checks[name]
    batch=read_tsv(root/'inputs.tsv')
    assert [r['id']for r in batch]==[f'T{i:03}' for i in range(1,301)]
    assert len({p['grid'] for p in batch})==300
    assert all(valid(p['grid'])for p in batch)
    assert digest(''.join(p['grid']+'\n' for p in batch).encode())=='6ceb01e84d702de304afd9d371a5de3e146743e62977ffc96cd98fc8188e8f7d'
    assert Counter(p['group']for p in batch)=={'portrait':100,'scene':100,'mobile':100}
    for c in range(1,11):
        wanted={r['id'] for r in batch if r['cell']==str(c)}
        assert len(wanted)==30 and Counter(r['group']for r in batch if r['id']in wanted)=={'portrait':10,'scene':10,'mobile':10}
        for arm in 'BU':
            a=design['groups'][str(c)][arm]
            assert len(a['order'])==30 and set(a['order'])==wanted
            assert digest(guides[f'brief-{arm}.md']+b'\n'+guides['job-common.md'])==a['brief']
    return design

def check_recipe(o,source,n,local=False):
    assert o['code'] and valid(o['pixels'])
    assert len(o['steps'])==1+int(local)
    assert len(o['recipe']['layers'])==int(local)
    prev=source
    for j,st in enumerate(o['steps']):
        assert st['from']==prev and st['n']==j
        assert valid(st['pixels']) and 0<=st['changed']<=n
        assert (st['from']==st['pixels'])==(st['changed']==0)
        for key in ('new255','new0','nearWhite','nearBlack'):
            assert 0<=st[key]<=st['changed']
        assert 0<=st['gamut']<=n
        prev=st['pixels']
    assert prev==o['pixels']

def check_entry(row):
    n=row['width']*row['height']
    src=row['source']
    assert n>0 and valid(src)
    assert len(row['intent'])>=13 and len(row['regions'])==3
    for l,t,r,b in row['regions']:
        assert 0<=l<r<=1 and 0<=t<b<=1
    opts=row['options']
    assert 1<=len(opts)<=(3 if row['mode']=='B'else 5)
    assert ''.join(o['label']for o in opts)=='OABCD'[:len(opts)] and opts[0]['pixels']==src
    assert len({o['pixels']for o in opts})==len(opts)
    arms={}
    for o in opts:
        for a in [o,*o.get('aliases',[])]:
            check_recipe(a,src,n)
            assert a['pixels']==o['pixels']
            for v in a.get('variants',[]):
                assert v not in arms and v in ('00','01','10','11')
                arms[v]=a['recipe']['global']
    assert '00'in arms
    if row['mode']=='B':
        assert set(arms)<={'00','11'}
    else:
        for v in ('01','10'):
            if v in arms:
                tone=arms[v[0]*2]
                colour=arms[v[1]*2]
                assert arms[v]==dict(curve=tone['curve'],chroma=colour['chroma'],balance=colour['balance'])
    init=row['initial']
    by={o['label']:o for o in opts}
    assert len(init['reason'])>=11 and init['pixels']==by[init['pick']]['pixels']
    assert list(by)==[v['label'] for v in init['readings']]
    for s in init['readings']:
        quant=[int(v)for v in s['percentiles'].split('/')]
        assert len(quant)==3 and 0<=quant[0]<=quant[1]<=quant[2]<=255
        st=by[s['label']]['steps'][-1]
        assert (s['hi'],s['lo'])==(st['new255'],st['new0'])
        assert ('regions'in s)==(row['mode']=='U')
        if 'regions'in s:
            assert set(s['regions'])=={'T','R','P'} and all(len(a)==4 for a in s['regions'].values())
    trial=row['trial']
    base=by[trial['base']]
    assert len(trial['why'])>=11
    if 'attempt'in trial:
        a=trial['attempt']
        check_recipe(a,src,n,True)
        assert a['recipe']['global']==base['recipe']['global']
        assert a['steps'][0]==base['steps'][0]
        cov=trial['coverage']
        assert cov['changed']==a['steps'][-1]['changed']
        assert 0<=cov['changed']<=cov['selected']<=cov['spatial']<=n
        assert len(cov['windows'])==3
        for count,changed,peak in cov['windows']:
            assert 0<=changed<=count<=n and 0<=peak<=cov['peak']<=255
        assert ('localDeltaY'in trial)==(row['mode']=='U')
        if a['pixels']not in {o['pixels']for o in opts}:
            by['L']=a
    order=row['shuffled']
    assert order[0]=='O' and sorted(order)==sorted(by)
    final=row['final']
    assert final['from']==order['OABCDE'.index(final['pick'])]
    assert final['pixels']==by[final['from']]['pixels'] and valid(final['roundTrip'])
    assert len(final['reason'])>=11
    return by[final['from']]

def entries(root=ROOT):
    """Read the two independently locked ledgers and verify their candidate identities."""
    design=pretest(root)
    receipts=obj(root/'entries'/'receipts.json')
    sessions=receipts['sessions']
    assert receipts['runtime']['engine']==design['files']['proof.cjs']
    assert receipts['runtime']['recorder']==design['files']['trace.cjs']
    assert len(sessions)==20 and len({(s['cell'],s['mode'])for s in sessions})==20
    assert len({v for s in sessions for v in s['chain']})==400
    assert all(len(s['at'])==len(s['chain'])==20 and sorted(s['at'])==s['at'] and all(valid(v)for v in s['chain'])for s in sessions)
    allrows={}
    for c in range(1,11):
        batch=lines(root/'entries'/f'{c:02}.jsonl')
        assert len(batch)==60
        for arm in 'BU':
            assert any((s['cell'],s['mode'])==(c,arm) for s in sessions)
            side=[r for r in batch if r['mode']==arm]
            assert [q['id']for q in side]==design['groups'][str(c)][arm]['order']
            for j,r in enumerate(side,1):
                assert r['position']==j and r['cell']==c
                check_entry(r)
                allrows[r['id'],arm]=r
    assert len(allrows)==600 and len({r['source']for r in allrows.values()})==300
    for (i,m),r in allrows.items():
        assert r['source']==allrows[i,'U']['source']
    return allrows

def check_boards(root,rows):
    votes=read_tsv(root/'choices.tsv')
    by={(int(v['round']),int(v['session']),int(v['n'])):v for v in votes}
    assert len(by)==900
    sheets=obj(root/'entries'/'panels.json')
    assert len(sheets)==len({s['sha']for s in sheets})==150
    assert len({(s['round'],s['session'],s['page'])for s in sheets})==150
    for sheet in sheets:
        k,j,t=sheet['round'],sheet['session'],sheet['page']
        assert 1<=t<=10 and valid(sheet['sha']) and len(sheet['images'])==6
        for offset,debug in enumerate(sheet['images'],1):
            n=(t-1)*6+offset
            v=by[k,j,n]
            i=v['id']
            l=v['left']
            r='B' if l=='U'else 'U'
            assert debug==dict(n=n,order=[rows[i,l]['source'],rows[i,l]['final']['pixels'],rows[i,r]['final']['pixels']])

def verify(root=ROOT):
    rows=entries(root)
    check_boards(root,rows)
    report,cases=calculate(root)
    assert obj(root/'report.json')==report
    assert lines(root/'cases.jsonl')==cases
    assert len({c['id']for c in cases})==300
    assert len({r['reason'] for r in read_tsv(root/'choices.tsv')})==900
    from diagnostics import diagnostics
    from selection import evaluate
    summary,details=evaluate(root)
    assert obj(root/'selection-report.json')==summary
    assert lines(root/'selection-cases.jsonl')==details
    checks=diagnostics(root)
    assert obj(root/'diagnostics.json')==checks
    total=sum(q['replayed']for q in checks['volume'].values())
    assert len(details)==300 and len({r['intent']for r in rows.values()})==600
    print('Checked 600 separate multi-candidate rankings and 300 reference comparisons.')
    print(f'Checked 300 matched inputs, 600 decisions with {total} candidate records, 150 panels and 900 votes.')
    print('Primary', report['primary'])

if __name__=='__main__':
    verify()
