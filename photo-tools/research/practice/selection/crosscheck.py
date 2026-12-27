"""Independent primary replay by on-screen pixels. No imports from the scoring code.

Do not read OAB order fields, tickets, assignment or trial files to recover votes.
Use the letter printed on the selected tile. Compare to frozen tables only at the end.
"""
from bisect import bisect_left, bisect_right
from collections import Counter, defaultdict
from fractions import Fraction
from itertools import product
from math import comb, isclose, sqrt
from pathlib import Path
import json

HERE=Path(__file__).resolve().parent

def records(name):
    with (HERE/(name+'.jsonl')).open(encoding='utf8') as f:
        for line in f:
            yield json.loads(line)

def strips(kind,steps):
    result={}
    for board in records('boards/'+kind):
        if board['step'][0] not in steps:
            continue
        for n,(ident,row) in enumerate(zip(board['ids'],board['proof'],strict=True),1):
            key=board['team'],board['step'],n
            assert key not in result
            result[key]=ident,row
    return result

def pull(sheets,answer,letter='v',team=None):
    key=team or answer['team'],letter+str(answer['page']),answer['line']
    ident,row=sheets.pop(key)
    if 'id' in answer:
        assert ident==answer['id']
    cards={}
    for card in row:
        if card['title']=='--':
            continue
        printed=card['title'].split()[-1]
        assert printed not in cards
        cards[printed]=(card['pixels'],card['tile'])
    return ident,cards

def recover():
    pages=strips('authors','ph')
    opinions=defaultdict(list)
    review=strips('c','v')
    for v in records('votes/c'):
        ident,display=pull(review,v)
        assert set(display)==set('XYZ')
        opinions[ident].append(display.get(v['at']))
    assert not review
    methods={}
    for j in range(1,26):
        team=f'a{j:02d}'
        for r in records(f'authors/{j:02d}'):
            ident,initial=pull(pages,r['initial'],'p',team)
            i,again=pull(pages,r['self'],'h',team)
            assert i==ident==r['id'] and i not in methods
            assert set(initial)==set('OAB') and set(again)==set('XYZ')
            inverse={v:k for k,v in initial.items()}
            assert len(inverse)==3 and set(inverse)==set(again.values())
            p=r['initial']['at']
            first=initial[p]
            second=again.get(r['self']['at']) or first
            a,b=opinions.pop(i)
            both=a if a and a==b else first
            duplicate=len({t[1] for t in inverse})<3
            keys={'id':i,'P':p,'H':p if duplicate else inverse[second],
                  'D':p if duplicate else inverse[both],'duplicate':duplicate}
            methods[i]=keys,{m:initial[keys[m]] for m in 'PHD'}
    assert len(methods)==600 and not pages and not opinions
    return methods

def with_locals(methods):
    pages=strips('local','s')
    picked={}
    for r in records('local'):
        i,row=pull(pages,r,'s')
        key=i,row['B']
        assert key not in picked
        picked[key]=row[r['pick']]
    assert not pages
    assert set(picked)=={(i,v) for i,(_,by_method) in methods.items() for v in by_method.values()}
    return {i:{k:picked[i,v] for k,v in side.items()} for i,(_,side) in methods.items()}

def read_pairs(prefix):
    pages=strips(prefix,'v')
    comparisons=defaultdict(list)
    for v in records('votes/'+prefix):
        i,row=pull(pages,v)
        left,right=row['A'][1],row['B'][1]
        assert left!=right and v['at'] in ('A','B','T','R')
        answer=row[v['at']][1] if v['at'] in row else v['at']
        comparisons[i,frozenset([left,right])].append((left,right,answer))
    assert not pages
    for x,y in comparisons.values():
        assert x[:2]==y[:2][::-1]
    return dict(comparisons)

def outcome(i,before,after,pairs,used):
    if before[0]==after[0]:
        assert before[1]==after[1]
        return 'same'
    if before[1]==after[1]:
        return 'display'
    key=i,frozenset((before[1],after[1]))
    used.add(key)
    a,b=[row[-1] for row in pairs[key]]
    if a!=b:
        return 'split'
    return {before[1]:'L',after[1]:'W','T':'T','R':'R'}[a]

def flips(deltas):
    # Enumerate two halves independently. Count central sums strictly between
    # the observed tails. Even a zero block has two possible signs.
    def support(v):
        return [sum(a*b for a,b in zip(sign,v)) for sign in product((1,-1),repeat=len(v))]
    cut=len(deltas)//2
    xs=support(deltas[:cut])
    ys=sorted(support(deltas[cut:]))
    limit=abs(sum(deltas))
    if limit==0:
        return Fraction(1)
    central=sum(bisect_left(ys,limit-x)-bisect_right(ys,-limit-x) for x in xs)
    return 1-Fraction(central,len(xs)*len(ys))

def primary_math(verdicts):
    counts=Counter(verdicts)
    net=counts['W']-counts['L']
    n=counts['W']+counts['L']
    exact=Fraction(sum(comb(n,k) for k in range(n+1) if abs(2*k-n)>=abs(net)),2**n)
    values=[{'L':-1,'W':1}.get(v,0) for v in verdicts]
    blocks=[sum(values[k:k+24]) for k in range(0,len(values),24)]
    assert len(blocks)==25
    grouped=flips(blocks)
    z2=1.959963984540054**2
    # Invert the score inequality as a quadratic.
    interval=None
    if n:
        a,b,c=n+z2,2*counts['W']+z2,counts['W']**2/n
        interval=[(b+t*sqrt(b*b-4*a*c))/(2*a) for t in (-1,1)]
    return dict(cells=blocks,w=counts['W'],l=counts['L'],net=net,same=counts['same'],
                display=counts['display'],tie=counts['T'],reject=counts['R'],split=counts['split'],
                n=len(values),shown=len(values)-counts['same']-counts['display'],decisive=n,
                rate=net/len(values),wilson=interval,pSign=exact,pCluster=grouped,p=max(grouped,exact))

def audit():
    methods=recover()
    raw={i:v for i,(_,v) in methods.items()}
    local=with_locals(methods)
    decisions={}
    tests={}
    for stage,prefix,pictures in [('base','u',raw),('final','f',local)]:
        pairs=read_pairs(prefix)
        used=set()
        for k in 'HD':
            state=[]
            for i,s in sorted(pictures.items()):
                answer=outcome(i,s['P'],s[k],pairs,used)
                decisions[i,stage,k]=answer
                state.append(answer)
            tests[k+'-'+stage]=primary_math(state)
        assert used==set(pairs)
    for k,test in tests.items():
        values=[x['p']*sum(y['p']>=x['p'] for y in tests.values())
                for x in tests.values() if x['p']<=test['p']]
        test['pHolm']=min(Fraction(1),max(values))
        test['decision']='inconclusive' if test['pHolm']>=Fraction(1,20) else (
            'better' if test['net']>0 else 'worse')
    # Only now read the published records.
    assert [x for x,_ in methods.values()]==list(records('choices'))
    for r in records('outcomes'):
        assert decisions.pop((r['id'],r['stage'],r['mode']))==r['outcome']
    assert not decisions
    saved=json.loads((HERE/'results.json').read_text(encoding='utf8'))
    assert tests.keys()==saved.keys()
    for k,test in tests.items():
        assert test.keys()==saved[k].keys()
        for name,v in test.items():
            recorded=saved[k][name]
            if name=='wilson' and v is not None:
                assert all(isclose(a,b,rel_tol=0,abs_tol=1e-12) for a,b in zip(v,recorded,strict=True))
            elif isinstance(v,Fraction):
                assert isclose(float(v),recorded,rel_tol=1e-12,abs_tol=0)
            else:
                assert v==recorded,(k,name)
    print('Independent printed-tile replay verified 600 choices, 2400 outcomes and 4 complete statistical records')

if __name__=='__main__':
    audit()
