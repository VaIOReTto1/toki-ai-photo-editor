"""Check snow study tables offline. Original public preview files are optional."""
import sys,json,argparse
from pathlib import Path
sys.dont_write_bytecode=True
root=Path(__file__).resolve().parent

def get(name):
    return json.loads((root/(name+'.json')).read_text())

def diff(ar,br,rects):
    import numpy as np
    p,q=rects if len(rects)==2 else (rects,rects)
    x,y,r,b=p
    X,Y,R,B=q
    delta=np.abs(ar[y:b,x:r].astype(int)-br[Y:B,X:R].astype(int))
    return [round(float(delta.mean()),3),int(delta.max())]

def check(directory=None,modules=None):
    if directory:
        sys.path.insert(0,str(modules or root.parents[1]/"light-scenes"))
        import review_sources as review
        from chroma import verify
        from orientation import identify
    items=get('pairs')
    cards=get('cards')
    om=get('order-check')
    rb=get('card2_rb')
    frames={}
    for rows,table in ((items,get('measurements')),(cards,get('card_measurements'))):
        assert {v['id'] for v in rows}==set(table)
        count=valid=anchors=0
        for row in rows:
            name=row['id']
            data=table[name]
            assert set(data['regions'])==set(data['deltaY'])==set(row['regions'])
            assert len(data['anchors'])==len(row['landmarks'])
            good=[a for a in data['anchors'] if a['usable']]
            assert len(good)>=8
            radius=data['shift']
            assert radius==(2 if data['separateBoxes'] else max([1]+[abs(d) for a in good for d in a['offset']]))
            count+=len(row['regions'])
            valid+=len(good)
            anchors+=len(data['anchors'])
            for i,k in enumerate(('before','after')):
                f=row[k];w,h=f['size']
                assert frames.setdefault(f['id'],f['sha256'])==f['sha256']
                X,Y,R,B=f.get('panel',[0,0,w,h])
                for n,r in row['regions'].items():
                    x,y,u,v=r if len(r)==4 else r[i]
                    assert x>=X+radius and y>=Y+radius and u<=R-radius and v<=B-radius
                    assert min(u-x,v-y)>=6
                    a,b=data['regions'][n]
                    lo,hi=data['deltaY'][n]
                    assert lo-.011<=b['y']-a['y']<=hi+.011
            if 'panel' in row['before']:
                assert row['before']['id']==row['after']['id']
                assert row['before']['panel'][2]==row['after']['panel'][0]
            if directory:
                if review.subject(directory,row)!=data: raise ValueError(name)
                if 'sampleChecks' in row:
                    a,b=[review.get_frame(directory,row[z]) for z in ('before','after')]
                    got={n:diff(a,b,r) for n,r in row['regions'].items()}
                    if got!=row['sampleChecks']: raise ValueError(name+' matched samples')
        print(len(rows),'组',count,'框',valid,'/',anchors,'有效锚点')
    for p,q in zip(cards,cards[1:]):
        assert p['after']==q['before']
    assert cards[1]['id']=='SC02' and set(cards[1]['regions'])==set(rb)
    for entry in rb.values():
        (l,h),(L,H)=entry['ranges']
        assert abs(L-h-entry['delta'][0])<.0015 and abs(H-l-entry['delta'][1])<.0015
    n=items[-1]
    assert n['id']=='SN03' and set(n['regions'])==set(om['perBox'])
    assert all(v['mae'][0]>v['mae'][1] for v in om['perBox'].values())
    for j in (0,1):
        assert abs(sum(v['mae'][j] for v in om['perBox'].values())/len(om['perBox'])-om['meanRGBError'][j])<.0011
    if directory:
        if verify(directory,cards[1])!=rb: raise ValueError('SC02 R-B')
        aux=identify((directory/(om['id']+'.raw')).read_bytes(),get('measurements')['SN03'],n['regions'])
        if any(om[k]!=v for k,v in aux.items()):raise ValueError('SN03 reference')
    print(len(frames),'张图表源文件，另有 1 张成片参照。','已量测原图。' if directory else '本次仅核对索引与数表。')

if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--photos',type=Path,help='Folder with exact public previews as <id>.raw')
    cli.add_argument('--modules',type=Path,help='Folder containing review_sources.py')
    options=cli.parse_args()
    check(options.photos,options.modules)
