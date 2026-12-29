"""Repeat the first lightness check and compare shot-level guidance to the intended change only."""
import argparse
import json
from pathlib import Path
import numpy as np
from study import ARMS, HERE, answers, roster, s
import diagnose


def reports(data,fields):
    # Conditional on the advice itself, not a claim about a Meitu slider or the author's action.
    vals={}
    for key in ARMS:
        rows=[]
        for q in data:
            entry=fields[key][q['slot']]
            moves=dict(entry['fields'])
            vert=[z['energy']['both']for z in q['truth'] if 'both'in z['energy']]
            if not vert:continue
            desired=entry['c']
            x=np.stack([e['raw']for e in vert])
            delta=np.stack([e['residual']for e in vert])
            flags=np.array([
                [('-'+word in moves)*-1+('+'+word in moves)for word in ('色温','饱和度')],
                desired])
            actual=np.stack([s.direction(x,2),s.direction(delta,2)])
            rows.append((flags,actual))
        outcomes={}
        for d,src in enumerate(('control','intent')):
            table=np.zeros((2,2,3,3))
            for flags,actual in rows:
                for origin in range(2):
                    for axis in range(2):
                        idx=int(flags[d,axis])+1
                        table[origin,axis,idx]+=np.bincount(actual[origin,:,axis]+1,minlength=3)/actual.shape[1]
            assert np.allclose(table.sum(axis=(-2,-1)),len(rows))
            outcomes[src]=table
        vals[key]=outcomes
    return vals


def calculate(archive,work):
    fields,digests=answers(work)
    assert digests==json.loads((HERE/'results.json').read_bytes())['hashes']
    rows=diagnose.read(archive,work,roster)
    assert len(rows)==300 and all(v['truth']for v in rows)
    table={}
    for g in ('all',*s.SCENES):
        data=[r for r in rows if g=='all'or r['group']==g]
        table[g]=dict(colour=diagnose.light(data),comparisons=reports(data,fields))
    return s.clean(table)


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('archive',type=Path)
    cli.add_argument('work',type=Path)
    cli.add_argument('--check',action='store_true')
    args=cli.parse_args()
    result=calculate(args.archive,args.work)
    if args.check:
        assert result==json.loads((HERE/'colour.json').read_bytes())
        print('Lightness and colour observations agree.')
    else:
        print(json.dumps(result,ensure_ascii=False,allow_nan=False,separators=(',',':')))
