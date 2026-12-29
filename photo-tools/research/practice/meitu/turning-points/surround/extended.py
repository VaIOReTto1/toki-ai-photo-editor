"""Follow-up for the two recordings with the largest main changes. Exploratory, not new subjects."""
import near
from near import Path, json, np, REC, HERE, check_stream, argparse, tidy


def variant(pre,post,pos,tol=3,limit=25):
    pairs=near.matching(pre,pos,8,tol,limit)
    if not len(pairs):return dict(n=0)
    a,b=pairs.T
    preY=pre[:,3]
    rgb=pre[a,:3]-pre[b,:3]
    effect=(post-preY)[a]-(post-preY)[b]
    # Points in the same general part of the image can share neighbouring pixels.
    leave=[]
    for k in range(16):
        keep=(pos[a,2]!=k)&(pos[b,2]!=k)
        if keep.sum()>=6:leave.append(np.median(effect[keep]))
    cells=[len(set(pos[i,2])) for i in (a,b)]
    # The first pair is the one with the closest initial colour in the eligible population.
    def sample(i):
        return dict(corner=pos[i,:2],rgb=pre[i,:3],y=preY[i],near=pre[i,5],moved=post[i]-preY[i])
    return dict(n=len(a),cells=cells,y=np.median(effect),
                leave=[min(leave),max(leave)] if leave else None,
                brightest=np.max(np.abs(rgb)),example=[sample(a[0]),sample(b[0])])


def inspect(key,source,folders):
    path=source['url'].split('?')[0].split('/')[-1]+'.mp4'
    file,=[d/path for d in folders if (d/path).is_file()]
    rect=near.WINDOW[key]
    x,y,w,h=rect
    steps=source['steps'][:4]
    frames={k for s in steps for k in s['startSamples']+s['endSamples']}
    cfg=dict(source,steps=[dict(path=[[i,0]])for i in sorted(frames)])
    boxes={'main':rect,'offset':[x+4,y+4,w-4,h-4]}
    grids={mode:near.places(box,8)for mode,box in boxes.items()}
    info={mode:{} for mode in boxes}
    for f,im in check_stream(cfg,file):
        for m,box in boxes.items():info[m][f]=near.field(im,box,8,True)
    data={}
    for i,step in enumerate(steps,1):
        data[i]={}
        for m,box in boxes.items():
            p,e=[np.median([info[m][f][0]for f in step[edge]],axis=0)
                 for edge in ('startSamples','endSamples')]
            d=data[i]
            d[m]=variant(p,e[:,3],grids[m])
            if m=='main':
                d['strict']=variant(p,e[:,3],grids[m],1)
                d['high']=variant(p,e[:,3],grids[m],3,50)
                d['wide']=variant(p,e[:,3],grids[m],2,15)
                base=json.loads((HERE/'readings.json').read_text())[key][str(i)]['main']
                assert d[m]['n']==base['n']and abs(d[m]['y']-base['y'])<1e-5
    return data


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folders',type=Path,nargs='+')
    parser.add_argument('--check',action='store_true')
    args=parser.parse_args()
    reg=json.loads((REC/'panels.json').read_text())
    out=tidy({k:inspect(k,reg[k],args.folders)for k in ('hat','duo')})
    if args.check:
        assert out==json.loads((HERE/'extended.json').read_bytes())
        print('Recomputed matched tiles on two clips.')
    else:print(json.dumps(out,ensure_ascii=False,allow_nan=False,separators=(',',':')))
