"""Inspect the local index and optional original public previews. No network or writes."""
from pathlib import Path
import json
import sys
import argparse
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent

def read(filename):
    return json.loads((HERE/(filename+'.json')).read_text())

def check(photos=None, modules=None):
    if photos:
        if modules:
            sys.path.insert(0,str(modules))
        else:
            sys.path.insert(0,str(HERE.parents[1]/"light-scenes"))
        from review_sources import subject
    pairs=read('pairs')
    steps=read('steps')
    legs=read('transitions')
    ends=read('measurements')
    stages=read('transition_measurements')
    assert {p['id'] for p in pairs}==set(ends)==set(steps)
    assert {p['id'] for p in legs}==set(stages)
    frames,details,groups={},{},{}
    for src,measures in [(pairs,ends),(legs,stages)]:
        count=anchors=valid=0
        for p in src:
            q=p['id']
            groups[q]=p
            m=measures[q]
            if photos:
                if subject(photos,p)!=m:
                    raise ValueError('原预览复算不符 '+q)
            assert len(m['anchors'])==len(p['landmarks'])
            assert set(m['regions'])==set(m['deltaY'])==set(p['regions'])
            use=[a for a in m['anchors'] if a['usable']]
            assert len(use)>=6
            valid+=len(use)
            anchors+=len(m['anchors'])
            count+=len(m['regions'])
            sep=all(len(x)==2 for x in p['regions'].values())
            peak=max(abs(v) for a in use for v in a['offset'])
            assert sep==m['separateBoxes'] and (sep or peak<=5)
            assert (2 if sep else max(1,peak))==m['shift']
            for j,key in enumerate(('before','after')):
                fr=p[key]
                f=fr['id']
                assert frames.setdefault(f,fr)==fr
                for n,rect in p['regions'].items():
                    box=rect[j] if sep else rect
                    u,v,r,b=box
                    w,h=fr['size']
                    assert min(u,v,w-r,h-b)>=m['shift'] and r>u and b>v
                    rr=m['regions'][n]
                    lo,hi=m['deltaY'][n]
                    assert lo-.011<=rr[1]['y']-rr[0]['y']<=hi+.011
                    assert details.setdefault((f,n),(box,rr[j]))==(box,rr[j])
        print(len(src),'对照',count,'框',valid,'/',anchors,'有效锚点')
    assert len(frames)==len({f['grid24'] for f in frames.values()})
    for k,page in steps.items():
        assert page['url']==groups[k]['url']
        chain=[p['frame'] for p in page['sequence'] if 'frame' in p]
        assert chain[0]==k+'a' and chain[-1]==k+'b'
        assert len(page['adjacent'])==len(chain)-1
        for x,y,code in zip(chain,chain[1:],page['adjacent']):
            p=groups[code]
            assert (x,y)==(p['before']['id'],p['after']['id'])
        for t in page.get('sameGridAndBoxes',[]):
            f=frames[t['asFrame']]
            assert f['grid24']==t['grid24'] and f['sha256']!=t['sha256']
    print(len(frames),'画面',len({p['url'] for p in pairs}),'公开页面','已复算图像' if photos else '仅核对索引和表内一致性')

if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--photos',type=Path,help='Folder containing exact original previews named by frame id')
    cli.add_argument('--modules',type=Path,help='Folder containing review_sources.py')
    args=cli.parse_args()
    check(args.photos,args.modules)
