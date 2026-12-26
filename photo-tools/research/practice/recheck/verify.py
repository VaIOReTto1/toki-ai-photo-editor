"""Check the public evidence ledger. Replaying pixels requires the licensed research cache."""
from pathlib import Path
from collections import Counter
from statistics import median
import json
import re

root=Path(__file__).resolve().parent
rows=[]
for p in sorted((root/'records').glob('*.jsonl')):
    items=[json.loads(line) for line in p.read_text(encoding='utf-8').splitlines()]
    rows.extend(items)
    if p.stem=='uncertain':
        assert len(items)==231 and all('panels' not in r for r in items)
        continue
    notes=(root/'topics'/(p.stem+'.md')).read_text(encoding='utf-8')
    assert notes.count('### ')==len(items)
    assert all(r['batch']==p.stem+'5' and notes.count(' · '+r['id']+' · ')==1 for r in items)
assert len(set(r['id'] for r in rows))==len(rows)==540
assert len(set(r['source'] for r in rows))==540
assert len({v['theme']for v in rows})==27
assert set(Counter(v['theme']for v in rows).values())=={20}
assert len({(v['batch'],v['n'])for v in rows})==540
assert all(1<=v['n']<=20 for v in rows)
old,late,original,tie=([r for r in rows if r['votes']==[k,k]] for k in ['base','own','source','tie'])
assert [len(old),len(late),len(original),len(tie)]==[179,130,11,1]
assert sum(r['votes'][0]!=r['votes'][1] for r in rows)==219
assert sum(r['self']=='own' for r in old)==105
assert sum(r['closer96']for r in old)==93
assert all(v['closer96']==(v['referenceDelta96']<0) for v in rows)

def support(r,key,side):
    pairs={'tone':[('00','10'),('01','11')],'colour':[('00','01'),('10','11')]}
    return all(p['ranks'][a if side==0 else b]<p['ranks'][b if side==0 else a]
               for p in r['panels'] for a,b in pairs[key])

def result(r,x,y):
    if any({x,y}<=set(e) for e in r['panels'][0]['equal']):
        return 'same'
    vals=[]
    for q in r['panels']:
        a,b=q['ranks'][x],q['ranks'][y]
        vals.append('tie' if a==b else x if a<b else y)
    return vals[0] if vals[0]==vals[1] else 'split'

def hybrid(r):
    return any(all(p['ranks'][k]<min(p['ranks']['P'],p['ranks']['Q']) for p in r['panels'])
               for k in ['01','10'])
def delta(r,key,area='frame'):
    x=r[area]['frame']
    return x['own'][key]-x['base'][key]
def count(group,fn,keys):
    c=Counter(map(fn,group))
    assert set(c)<=set(keys)
    return [c[k] for k in keys]
for r in rows:
    w,h=r['width'],r['height']
    assert 0<w<=256 and 0<h<=256 and r['frame']['n']==w*h
    if r not in old+late:
        assert 'independent' not in r
        continue
    a,b,c,d=r['independent']['rect']
    assert [a*w//100,b*h//100,(c*w+99)//100,(d*h+99)//100]==r['window']
    l,t,z,u=r['window']
    assert 0<=l<z<=w and 0<=t<u<=h and (z-l)*(u-t)==r['region']['n']
    assert r['independent']['label']==r['region']['tag']
    assert len(r['independent']['why'])>=28 and len(r['independent']['next'])>=19
    assert len(r['panels'])==2
    assert r['panels'][0]['equal']==r['panels'][1]['equal'] or (
        sorted(r['panels'][0]['equal'])==sorted(r['panels'][1]['equal']))
    for p in r['panels']:
        assert set(p['ranks'])=={'00','01','10','11','P','Q','O'}
        assert len(p['note'])>=20 and set(p['ranks'].values())==set(range(1+max(p['ranks'].values())))
        assert all(len({p['ranks'][i] for i in same})==1 for same in p['equal'])
    for k in ['base','own']:
        y=r[k]
        assert len(y['recipe']['layers'])+1==len(y['applied'])
        for n,x in enumerate(y['applied']):
            assert n==x['n'] and 0<=x['changed']<=w*h
            assert all(0<=x[m]<=x['changed'] for m in ['new255','new0'])
            assert re.fullmatch('[a-f0-9]{64}',x['digest'])
        assert y['applied'][-1]['digest']==y['pixels']
    for area in ['frame','region']:
        changes=r[area]['delta']
        for k in ['Y','wc']:
            assert abs(sum(changes[v][k] for v in ['tone','colour','local'])-changes['final'][k])<.003
            assert abs(changes['final'][k]-delta(r,k,area))<.002

for j,group in enumerate([old,late]):
    assert count(group,lambda r:r['independent']['pick'],['base','own','original','tie'])==(
        [143,26,6,4],[39,82,5,4])[j]
    assert sum(delta(r,'span')>0 for r in group)==[150,90][j]
    assert abs(median(delta(r,'span')for r in group)-[8.32,6.99][j])<.006
    assert [sum(support(r,k,side)for r in group) for k in ['tone','colour']for side in [0,1]]==(
        [48,18,26,7],[6,34,5,19])[j]
    assert count(group,lambda r:result(r,'11','Q'),['Q','11','tie','split','same'])==(
        [14,11,41,79,34],[17,5,32,50,26])[j]
    assert count(group,lambda r:result(r,'P','Q'),['P','Q','tie','split'])==(
        [81,30,7,61],[15,59,11,45])[j]
    assert sum(map(hybrid,group))==[9,6][j]
for what,score,sign,n,m in [('亮部','p90',1,32,28),('暗部','p10',-1,21,20)]:
    sel=[r for r in old if r['independent']['issue']==what and r['independent']['pick']=='base']
    assert len(sel)==n and sum(delta(r,score,'region')*sign>0 for r in sel)==m
assert sum(r['self']=='own' and r['independent']['pick']=='base' for r in old)==80
print('Checked 540 historical cases, 179 reversals, 130 controls, 618 independent rankings.')

# The additional viewing was unblinded. Never convert it to extra votes.
from math import floor,ceil
from statistics import mean
probes=[r for r in rows if 'probe' in r]
assert {r['id'] for r in probes}=={r['id'] for r in old}
assert len({r['probe']['note']for r in probes})==179
counts=[]
for r in probes:
    v=r['probe']
    doc=(root/'topics'/(r['batch'][:-1]+'.md')).read_text(encoding='utf-8')
    assert len(v['note'])>=40 and doc.count(v['note'])==1
    assert len(v['points'])==3 and set(v['versions'])==set('OPQC')
    for j,p in enumerate(v['points']):
        assert p['label'] and p['label'] in doc
        assert 0<=p['x']<=100 and 0<=p['y']<=100
        def side(q,w):
            return ceil(min(q+3,100)/100*w)-floor(max(q-3,0)/100*w)
        assert p['n']==side(p['x'],r['width'])*side(p['y'],r['height'])
        counts.append(p['n'])
        for z in v['versions'].values():
            assert len(z)==3
            t=z[j]
            assert 0<=t['meanY']<=255 and -255<=t['redMinusBlue']<=255
            assert 0<=t['any0']<=p['n'] and 0<=t['any255']<=p['n']
assert (len(counts),min(counts),max(counts))==(537,176,221)

def compare_gaps(r,a,b,k='meanY'):
    def gaps(j):
        x,y,z=(m[k]for m in r['probe']['versions'][j])
        return x-y,x-z,y-z
    return mean(abs(u-v)for u,v in zip(gaps(a),gaps(b)))
for key,moved,closer,prior in [('meanY',134,102,74),('redMinusBlue',139,110,86)]:
    assert sum(compare_gaps(r,'Q','O',key)>compare_gaps(r,'P','O',key) for r in probes)==moved
    less=[r for r in probes if compare_gaps(r,'Q','C',key)<compare_gaps(r,'P','C',key)]
    assert len(less)==closer and sum(r['independent']['pick']=='base'for r in less)==prior
assert sum((compare_gaps(r,'Q','C')<compare_gaps(r,'P','C'))!=r['closer96']for r in probes)==61
print('Checked 537 hand-located samples and their four matched readings.')

# Descriptive checks on the entire old sample, including votes without a clear winner.
def net(row):
    a,b=row['votes']
    return (int(a=='own')-int(a=='base'))if a==b else 0
def totals(xs):
    counts=Counter(net(r)for r in xs)
    return [counts[k] for k in (-1,1,0)]
per_topic=[sum(net(r) for r in rows if r['theme']==topic)for topic in {r['theme']for r in rows}]
assert sum(per_topic)==-49 and sum(n<0 for n in per_topic)==17 and sum(n>0 for n in per_topic)==8
omitted=[sum(per_topic)-n for n in per_topic]
assert (min(omitted),max(omitted))==(-56,-40)
later='Q N AC X PA PB SA SB SC CA CB CC'.split()
assert [totals(q for q in rows if (q['batch'][:-1] in later)==v)for v in (False,True)]==[[105,69,126],[74,61,105]]
assert [totals(q for q in rows if q['self']==v)for v in ('base','own','ref')]==[[50,17,58],[105,81,126],[24,32,47]]
def wider(q,version):
    seg=q['frame']['frame']
    return seg[version]['span']>seg['base']['span']
assert [totals(q for q in rows if wider(q,'own')==m and wider(q,'reference')==n)
        for m in (True,False)for n in (True,False)]==[[102,73,126],[48,17,30],[18,24,45],[11,16,30]]
