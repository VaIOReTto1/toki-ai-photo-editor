"""Describe agreement on errors after the two small exercises. No rescoring."""
import argparse
import json
from pathlib import Path
import score as k
import transfer as j

HERE=Path(__file__).resolve().parent


def mistakes():
    k_order=k.shuffle(k.read('../photo/pairs'))
    km=k.read('../photo/measurements')
    kr={q:k.read(q) for q in k.READERS}
    kp=list(k.comparisons(k_order,km,kr,6))
    jp=j.inputs()
    js=j.cases(jp,j.read(str(j.EXISTING/'measurements')),{q:j.read(q) for q in j.PEOPLE})
    records={'K':{},'J':{},'pairs':{}}
    for row in kp:
        sign=row['actual']
        if row['stable'] and all(row['predicted'][q]!=sign for q in k.READERS):
            records['K'].setdefault(row['case'],[]).append([row['target'],row['centre'],
                *[row['predicted'][q] for q in k.READERS]])
    for ident, r in jp.items():
        name=r['id']
        for e in js[ident]:
            lo,hi=[j.classify(e[q],6) for q in ('lo','hi')]
            pred=[e['est'][q] for q in j.PEOPLE]
            if lo==hi and all(j.classify(v,6)!=lo for v in pred):
                records['J'].setdefault(name,[]).append([e['name'],e['delta'],*pred])
        for left, right in j.pair_list(js[ident],12):
            a,b=js[ident][left],js[ident][right]
            gaps=[a['est'][q]-b['est'][q] for q in j.PEOPLE]
            if max(gaps)<=0:
                records['pairs'].setdefault(name,[]).append([a['name'],b['name'],
                    round(a['delta']-b['delta'],4),*gaps])
    return records


if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--check',action='store_true')
    result=mistakes()
    if ap.parse_args().check:
        assert result==j.read('misses')
        print({k:sum(map(len,items.values())) for k,items in result.items()})
    else:
        print(json.dumps(result,ensure_ascii=False,indent=2))
