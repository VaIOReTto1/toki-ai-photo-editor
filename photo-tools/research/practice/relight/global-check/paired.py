"""Descriptive follow-ups to the registered tallies, restricted to the same global comparisons."""
from pathlib import Path
from collections import Counter, defaultdict
from audit import audit, sources, HERE
import json,sys

def evaluate():
    indexed=sources()
    calc=audit()
    pairs=defaultdict(dict)
    direction=defaultdict(Counter)
    position=defaultdict(Counter)
    for r in calc:
        k=r['mode']
        pairs[r['id']][k]=r
        if r['initial']=='O':
            continue
        entry=indexed[r['id'],k]
        old=r['initial']
        other='A' if old=='B'else 'B'
        position[old][r['tag']]+=1
        if r['tag']=='alternate':
            assert r['picks']==[other,other]
            y={q['label']:int(q['percentiles'].split('/')[1]) for q in entry['initial']['readings']}
            flag='up' if y[other]>y[old] else 'down' if y[other]<y[old] else 'level'
            direction[r['final']][flag]+=1
    same={}
    for tag in ('alternate','confirm'):
        parsed={}
        for i,p in pairs.items():
            assert set(p)=={'B','V'}
            if p['B']['final']=='other':
                assert p['V']['final']=='other'
                continue
            obs={v['final']:v['tag']==tag for v in p.values()}
            assert set(obs)=={'win','loss'}
            assert not any(v['initial']=='O' for v in p.values())
            parsed[i]='both' if all(obs.values()) else 'winOnly' if obs['win'] else 'lossOnly' if obs['loss'] else 'neither'
        assert len(parsed)==105
        same[tag]=dict(counts=Counter(parsed.values()),rows=parsed)
    return dict(paired=same,altMedian=direction,initialSlot=position)

if __name__=='__main__':
    path=HERE/'paired.json'
    table=evaluate()
    if '--write'in sys.argv and not path.exists():
        path.write_text(json.dumps(table,indent=2)+'\n')
    assert json.loads(path.read_text())==table
    print('Checked the paired breakdown on the same 105 inputs')
