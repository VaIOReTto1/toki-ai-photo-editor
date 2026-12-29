"""Post-hoc diagnostics. Use only aggregate data in output. No altered images."""
from collections import Counter
from pathlib import Path
import argparse
import json

import numpy as np
import records as r
import score as s


def solar(rgb):
    t=rgb.astype(np.float64).reshape(-1,3)/255.
    z=np.where(t<=.04045,t/12.92,((t+.055)/1.055)**2.4)
    xyz=z @ np.array([[.4124564,.3575761,.1804375],
                      [.2126729,.7151522,.0721750],
                      [.0193339,.1191920,.9503041]]).T / [.95047,1.,1.08883]
    k=(6/29)**3
    f=np.where(xyz>k,np.cbrt(xyz),(29/6)**2*xyz/3+4/29)
    x,y,m=f.T
    a=500*(x-y)
    b=200*(y-m)
    return (xyz.min(-1)>k), y*116, np.column_stack([b,np.hypot(a,b)]), t.max(-1)


def chroma(before,after):
    orig,i,p,x = solar(before)
    dest,h,q,y = solar(after)
    checks={'start':orig,'both':orig&dest,'strict':orig&dest&(x<250/255)&
            (y<250/255)&(p[:,1]>8)}
    out={}
    for name,mask in checks.items():
        if mask.sum()<100 or mask.mean()<.02:
            continue
        raw=(q[mask]-p[mask]).mean(0)
        unchanged=p[mask]*(h[mask]/i[mask])[:,None]
        brightness=(unchanged-p[mask]).mean(0)
        residual=(q[mask]-unchanged).mean(0)
        assert np.allclose(raw,residual+brightness)
        out[name] = dict(support=mask.mean(),raw=raw,proportional=brightness,residual=residual)
    return out


def read(root,work,roster_fn=r.roster):
    rows=roster_fn(work)
    for name, file, fn in [('portrait','scale/xmp/measured.csv',r.portrait),
                            ('scene','pairs/study/paired.csv',r.scene),
                            ('mobile','scale/s24/pairs.csv',r.mobile)]:
        selected=[q for q in rows if q['group']==name]
        refs=r.ledger(root,file,{q['sid'] for q in selected})
        for q in selected:
            x=r.load(root/q['file'])
            assert r.sha(x.tobytes())==q['pixels']
            original=r.y(x).reshape(-1)
            q['start']=np.percentile(original,[5,50,95])
            q['truth']=[]
            for before,after,rho in fn(root,q,x,refs[q['sid']]):
                a,b=[u.astype('float64').reshape(-1,3) for u in (before,after)]
                t=r.measure(a,b,rho)
                t['energy']=chroma(a,b)
                q['truth'].append(t)
    return rows


def hist(x,m):
    return np.stack([(s.direction(x,m)==i).mean(axis=0) for i in [-1,0,1]])


def light(rows):
    out={}
    for name in ('start','both','strict'):
        reports=[]
        for q in rows:
            sel=[e['energy'][name] for e in q['truth'] if name in e['energy']]
            if not sel:
                continue
            a,b,c=[np.stack([e[k]for e in sel]) for k in ('raw','proportional','residual')]
            reports.append(dict(support=np.mean([e['support']for e in sel]),
                raw=a.mean(0),proportional=b.mean(0),residual=c.mean(0),
                rawClass=hist(a,2),resClass=hist(c,2),
                changed=(s.direction(a,2)!=s.direction(c,2)).mean(0),
                reversed=(s.direction(a,2)*s.direction(c,2)==-1).mean(0)))
        if reports:
            out[name]=dict(n=len(reports),**{key:np.mean([v[key] for v in reports],axis=0)
                                             for key in reports[0]})
    return out


def use(choices):
    keys={x[0] for x in choices['fields']}
    return ('both' if '-高光' in keys else 'shadows') if '+暗部' in keys else (
            'highs' if '-高光' in keys else 'other')


def compare(rows,guesses,m=12):
    if not rows:
        return {'n':0}
    items=[]
    for q in rows:
        g=np.array(guesses[q['slot']]['y'])
        t=np.array([entry['y']for entry in q['truth']])
        p=s.direction(g[2]-g[0],m)
        d=s.direction(t[:,2]-t[:,0],m)
        matrix=np.zeros((3,3),float)
        matrix[p+1,:]=np.bincount(1+d,minlength=3)/len(d)
        items.append(dict(want=g,ref=t.mean(0),table=matrix,
                          reversals=(d*p==-1).mean(),
                          direct=np.abs(t-g).mean(),gap=np.mean(abs(s.differences(t)-s.differences(g)))))
    return dict(n=len(items),**{k:np.mean([v[k]for v in items],axis=0) for k in items[0]})


def report(rows, guesses):
    used=[q for q in rows if q['truth']]
    assert len(used)==297
    result={}
    for group in ('all',*s.SCENES):
        a=[r for r in rows if group=='all' or r['group']==group]
        b=[r for r in a if r['truth']]
        data={'responses':len(a),'n':len(b),'color':light(b)}
        for arm,z in guesses.items():
            def pick(tag):
                return [r for r in b if use(z[r['slot']])==tag]
            assert sum(len(pick(k))for k in ('both','shadows','highs','other'))==len(b)
            both=pick('both')
            data[arm]=dict(counts=Counter(use(z[r['slot']])for r in a),
                groups={k:compare(pick(k),z) for k in ('both','shadows','highs','other')},
                initial={k:compare([r for r in both if test(r['start'])],z)
                         for k,test in [('room',lambda v:v[2]<200),
                                        ('between',lambda v:200<=v[2]<235),
                                        ('near',lambda v:v[2]>=235)]},
                checks={m:compare(both,z,m) for m in (6,20)}, all=compare(b,z))
        result[group]=data
    return result


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('archive',type=Path)
    p.add_argument('work',type=Path)
    p.add_argument('--check',action='store_true')
    args=p.parse_args()
    guesses,digests=s.fixed_answers(args.work)
    assert digests==json.loads((r.HERE/'results.json').read_text())['hashes']
    data=s.clean(report(read(args.archive,args.work),guesses))
    if args.check:
        assert data==json.loads((r.HERE/'diagnosis.json').read_text())
        print('Post-hoc combination and color checks agree.')
    else:
        print(json.dumps(data,ensure_ascii=False,allow_nan=False,separators=(',',':')))
