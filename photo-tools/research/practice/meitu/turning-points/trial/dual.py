"""Hold the image fixed when comparing one double action against the other intentions."""
from maskscore import (Path, HERE, ARMS, Counter, answers, check_previous, json, np, argparse,
                       readballots, masked, r, roster, ballots, weighted_inputs, wrap, s,
                       SHOW, points)
from visual import ZERO


def span(t):
    return t['y'][2]-t['y'][0]


def pairs(cases,rows,props,visual):
    for q,v,p in zip(cases,rows,visual):
        if sum(q['dual'])!=1:
            continue
        k=np.where(q['dual'])[0][0]
        gaps=[span(g)for g in v['truth']]
        fav=None
        if p['p'][0]==p['p'][1] and len(p['p'][0])==1:
            fav=span([ZERO,*v['truth']][p['p'][0][0]])
        offer=props[ARMS[k]][v['slot']]
        rates=[np.mean([points(z)[k]for z in q['options'][kind]])for kind in SHOW]
        check=q['errors'][:,k]
        others=np.delete(q['errors'],k,axis=1).mean(axis=1)
        yield dict(source=v['group'],arm=ARMS[k],gap=np.mean(gaps),raw=gaps,fav=fav,
                   proposal=span(offer),rates=rates,n=q['lengths'][k],
                   other=np.delete(q['lengths'],k).mean(),selected=check,alternatives=others)


def describe(rows):
    if not rows:return dict(n=0)
    def total(name):
        return np.mean([v[name]for v in rows],axis=0)
    diff=np.stack([v['selected']-v['alternatives']for v in rows])
    return dict(n=len(rows),arm=Counter(v['arm']for v in rows),
                fieldCounts=[total('n'),total('other')],choice=total('rates'),
                expected=total('proposal'),target=total('gap'),
                selected=total('selected'),others=total('alternatives'),
                nearer=(diff< -1e-7).sum(0),equal=(abs(diff)<1e-7).sum(0))


def grouping(rows,key,t,unanimous=False):
    def sign(v):
        return int(v>t)-int(v< -t)
    valid=[q for q in rows if q[key] is not None and
           (not unanimous or len(set(sign(x)for x in q['raw']))==1)]
    return {label:describe([q for q in valid if sign(q[key])==idx])for idx,label in
            [(-1,'closer'),(0,'small'),(1,'wider')]}


def run(root,lab,work):
    check_previous(work,lab)
    props,sha=answers(work)
    full,h=readballots(work)
    added,extra=masked(work)
    reg=json.loads((HERE/'review.json').read_bytes())
    assert reg['proposals']==sha and reg['reviews']==h
    previous=json.loads((HERE/'masked.json').read_bytes())
    assert previous['sha']==extra
    rows=r.dataset(root,work,roster)
    looks,d=ballots(work)
    assert json.loads((HERE/'pictures.json').read_bytes())['forms']==d
    view=weighted_inputs(rows,props,full,looks)
    data=wrap(rows,props,full,added,work,view)
    sample=list(pairs(data,rows,props,view))
    all_=describe(sample)
    for idx,q in enumerate(SHOW):
        dual=previous['overall']['conditions'][q]['dual']
        assert len(sample)*2==dual['one']
        assert abs(all_['choice'][idx]*dual['one']-dual['onePicked'])<.00001
    return s.clean(dict(counts=Counter(str(int(sum(q['dual'])))for q in data),
                  errorsOf=['allReferences','visualChoices'],fields=['pair','direct','overall'],
                  forms=list(SHOW),summary=all_,
                  byGroup={g:describe([q for q in sample if q['source']==g])for g in s.SCENES},
                  byThreshold={str(t):dict(references=grouping(sample,'gap',t),
                    unanimous=grouping(sample,'gap',t,True),
                    sameVisual=grouping(sample,'fav',t))for t in [3,6,12]}))


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    for key in ('root','previous','work'):
        cli.add_argument(key,type=Path)
    cli.add_argument('--check',action='store_true')
    opts=cli.parse_args()
    out=run(opts.root,opts.previous,opts.work)
    if opts.check:
        assert out==json.loads((HERE/'dual.json').read_bytes())
        print('Rechecked same-image double action versus alternatives.')
    else:
        print(json.dumps(out,ensure_ascii=False,allow_nan=False,separators=(',',':')))
