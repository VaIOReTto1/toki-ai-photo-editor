"""Access the existing anonymous thumbnail pool only after forecasts are sealed."""
import argparse
from collections import defaultdict,Counter
from pathlib import Path
import json

from study import HERE, answers, r, roster, check_previous
from choices import digest

SIDES = 'uv'
POLICY = {'photo-plan.md':'c95ffc1d9c0e7523bb667bba1fd514592928f4e8c2791966fe2953285e1229fd',
          'photos.md':'af9117b521c1ae11c78d956b000e5362ba6446e1890ba61195d6bdd7c766c7dc'}


def mix(*keys):
    return digest(('|'.join(['TP-Q1']+list(map(str,keys)))).encode())


def schedule(groups):
    """First side balances the original. Circulant shift keeps it balanced on both sides."""
    fixed=defaultdict(list)
    for k,(group,n) in groups.items():
        if n>=2: fixed[group,n].append(k)
    table={}
    for (g,n),slots in sorted(fixed.items()):
        for j,k in enumerate(sorted(slots,key=lambda k:mix(g,n,'slot',k))):
            candidates=sorted(range(1,n),key=lambda a:mix(g,n,'position',k,a))
            start=(j+int(mix(g,n,'start'),16))%n
            candidates.insert(start,0)
            shift=1+(j//n+int(mix(g,n,'shift'),16))%(n-1)
            second=candidates[shift:]+candidates[:shift]
            assert all(a!=b for a,b in zip(candidates,second))
            table[k]={'u':candidates,'v':second}
        for side in SIDES:
            ct=Counter(table[k][side].index(0) for k in slots)
            assert all(abs(ct[i]-len(slots)/n)<1 for i in range(n))
    return table


def draw(root,rows):
    """Keep the verified original and references in their on-disk order, then shuffle."""
    paths={}
    for g,ledger,method in [('portrait','scale/xmp/measured.csv',r.portrait),
                            ('scene','pairs/study/paired.csv',r.scene),
                            ('mobile','scale/s24/pairs.csv',r.mobile)]:
        selected=[q for q in rows if q['group']==g]
        lookup=r.ledger(root,ledger,{q['sid'] for q in selected})
        for q in selected:
            k=q['slot']
            panel=[]
            def attach(name):
                src=r.load(root/name)
                key=r.sha(src.tobytes())
                assert key not in {s[1] for s in panel}
                panel.append((name, key))
                return src
            x=attach(q['file'])
            assert panel[0][1]==q['pixels']
            sid=q['sid']
            refs=lookup[sid]
            pairs=list(method(root,q,x,refs))
            if not pairs:
                continue
            if g=='portrait':
                used=set()
                for m in sorted(refs,key=lambda v:v['expert']):
                    if m['compatible']!='True' or m['same_pixels']!='False' or m['comparable']!='1':
                        continue
                    if m['output_pix'] in used:
                        continue
                    name='scale/xmp/cache/target'+m['expert']+'/'+sid+'.npy'
                    val=r.load(root/name)
                    if r.corr(r.y(x),r.y(val))>=.8:
                        used.add(m['output_pix'])
                        attach(name)
            elif g=='scene':
                attach('pairs/study/expertC/'+sid+'.npy')
            else:
                st,number=sid.split('/')
                attach('scale/s24/cache/'+st+'/srgb_images_style_0/'+number+'.npy')
            assert len(panel)==len(pairs)+1 and 2<=len(panel)<=4
            for j,(_,val,_) in enumerate(pairs,1):
                if g!='mobile':
                    assert r.sha(val.tobytes())==panel[j][1]
            paths[k]=(g,panel)
    orders=schedule({k:(g,len(p)) for k,(g,p) in paths.items()})
    return {k:{'frames':panel,'order':orders[k]} for k,(_,panel) in paths.items()}


def sealed(work):
    for name,d in POLICY.items():
        assert digest((HERE/name).read_bytes())==d
    assert digest((work/'photos.md').read_bytes())==POLICY['photos.md']
    _,hashes=answers(work)
    return hashes


def create(root,previous,work):
    hashes=sealed(work)
    check_previous(work,previous)
    paths=draw(root,roster(work))
    obj=json.dumps(dict(frames=paths,proposals=hashes),sort_keys=True,separators=(',',':'))+'\n'
    dest=work/'layout.json'
    if dest.exists():
        assert dest.read_text()==obj
    else:
        with dest.open('x') as f:f.write(obj)
    print('Verified placements',len(paths),Counter(len(v['frames']) for v in paths.values()),
          digest(obj.encode()))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for key in ('root','previous','work'):
        p.add_argument(key,type=Path)
    opts=p.parse_args()
    create(opts.root,opts.previous,opts.work)
