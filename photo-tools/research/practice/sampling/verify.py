"""Check overlap and candidate identity from the two separate study registers."""
import csv
from collections import Counter
from pathlib import Path
import json
import re

HERE=Path(__file__).resolve().parent
def read_lines(p):
    return [json.loads(line) for line in p.read_text(encoding='utf8').splitlines()]

def check(inputs_only=False):
    older=read_lines(HERE/'excluded.jsonl')
    ids=[p['grid'] for p in older]
    assert all(re.fullmatch('[0-9a-f]{64}',v) for v in ids)
    assert ids==sorted(set(ids)) and len(ids)==6938
    assert Counter(p['records'] for p in older)=={1:6937,2:1}
    used=set(ids)
    overlap=read_lines(HERE/'overlap.jsonl')
    key={q['id']:q for q in overlap}
    assert len(key)==len(overlap)==len({q['source'] for q in overlap})==480
    assert all(re.fullmatch('[0-9a-f]{64}',q['source']) and -1<=q['maxEarlier']<=.981 for q in overlap)
    labels=[]
    for folder,n,prefix,max_correlation,code in [
                ('blind',300,'T',.96964,'U'),('relight',180,'R',.97615,'V')]:
        path=HERE.parent/folder
        with (path/'inputs.tsv').open(encoding='utf8')as f:
            rows=list(csv.DictReader(f,delimiter='\t'))
        part=[r['id'] for r in rows]
        assert part==[f'{prefix}{i:03}'for i in range(1,n+1)]
        labels+=part
        new={r['grid']for r in rows}
        assert len(new)==n and not (used & new)
        used.update(new)
        assert max(key[i]['maxEarlier']for i in part)==max_correlation
        if not inputs_only:
            actual={(r['id'],r['mode']):r['source'] for f in (path/'entries').glob('*.jsonl') for r in read_lines(f)}
            assert actual=={(i,m):key[i]['source'] for i in part for m in ('B',code)}
    assert labels==list(key) and len(used)==7418
    other=read_lines(HERE/'other-grids.jsonl')
    assert Counter(r['role']for r in other)=={'own':6939,'after':6939,'redo':896,'base':540,'third':8}
    extra=[r['grid']for r in other]
    assert all(re.fullmatch('[0-9a-f]{64}',v) for v in extra)
    assert extra==sorted(set(extra)) and (used-set(ids)).isdisjoint(extra)
    common=set(ids).intersection(extra)
    assert len(common)==1 and [r["role"]for r in other if r["grid"]in common]==["after"]
    print('Grid exclusions checked. Old', len(ids), 'separate new sets 300 and 180, overlap 0.')
    if not inputs_only:
        print('All 960 entries match the registered research RGB digests.')

if __name__=='__main__':
    import sys
    check('--inputs-only'in sys.argv)
