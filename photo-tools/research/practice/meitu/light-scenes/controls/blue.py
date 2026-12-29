"""Additional B6/B7 checks. Native pixel measurements only. See measure.py."""
import argparse
from itertools import product
import json

import numpy as np

from measure import HERE, SOURCES, WEIGHTS, read_file, sky

REPORT=HERE / 'blue.json'

def extract(frame,box,dx,dy):
    x,y,X,Y=box
    rgb=frame[y+dy:Y+dy,x+dx:X+dx].astype(float)
    maxi,mini=rgb.max(axis=-1),rgb.min(axis=-1)
    c=maxi-mini
    denom=255-np.abs(maxi+mini-255)
    sat=np.divide(100*c,denom,out=np.zeros_like(c),where=denom>0)
    r,g,b=rgb.transpose(2,0,1)
    # Keep the blue-to-cyan sector where B is maximal and R minimal.
    blue=(r==mini)&(b==maxi)&(c>=18)
    hue=240-np.divide(60*(g-r),c,out=np.zeros_like(c),where=c>0)
    return np.stack((rgb@WEIGHTS,c,sat,denom,blue,hue)).reshape((6,-1))

def comparison(a,b):
    c=b[1]-a[1]
    s=b[2]-a[2]
    return np.array([np.sum((c>0)&(s<0)),np.sum((c>=4)&(s<=-.5)),np.sum(b[3]>a[3]),
                     a[3].mean(),b[3].mean(),np.sum((b[0]-a[0])<=-4)])

def match(sky_before,sky_after,lake_before,lake_after,width):
    """Match pixels in C strata by weighting both regions with smaller counts."""
    a=sky_before
    b=lake_before
    ia=(a[1]//width).astype(int)
    ib=(b[1]//width).astype(int)
    def summary(before,after,ix):
        keep=(before[4]>0)
        cnt=np.bincount(ix[keep],minlength=256//width+1)
        vals=np.stack([before[0],before[1],before[5],after[0]-before[0]])
        sums=np.stack([np.bincount(ix[keep],weights=i[keep],minlength=len(cnt)) for i in vals])
        return cnt,sums/np.maximum(cnt,1)
    na,sa=summary(a,sky_after,ia)
    nb,sb=summary(b,lake_after,ib)
    weight=np.minimum(na,nb)
    common=weight.sum()
    if not common:
        raise ValueError('no common colour bins')
    sky_avg=sa @ weight/common
    lake_avg=sb @ weight/common
    return np.array([common,np.sum(weight>0),*sky_avg,*lake_avg,sky_avg[3]-lake_avg[3]])

def describe(rows,keys):
    all_rows=np.stack(rows)
    return {k:[round(float(v),4) for v in (all_rows[len(rows)//2,i],all_rows[:,i].min(),all_rows[:,i].max())] for i,k in enumerate(keys)}

def run(folder):
    frames=[read_file(k,SOURCES['sky']['figures'][k],folder) for k in ['B6','B7']]
    shifts=list(product(range(-2,3),repeat=2))
    data={name: [[extract(f,sky['boxes'][name],*s) for s in shifts] for f in frames]
          for name in ['高空','低空','蓝水面']}
    out={'frames':['B6','B7'],'order':['nominal','min','max'],'regions':{},
         'matched':{},'shift_each_end':2}
    for name,(first,second) in data.items():
        result=describe([comparison(a,b) for a,b in product(first,second)],
                        ['C_up_S_down','C_ge_4_S_le_minus_half','denominator_up',
                         'denominator_before','denominator_after','Y_le_minus4'])
        out['regions'][name]={'rect':sky['boxes'][name],'n':first[0].shape[1],**result}
    for width in [1,5,10]:
        rows=[]
        for i,j in product(range(len(shifts)),repeat=2):
            # The same B6 offset applies to both regions, likewise for B7.
            rows.append(match(data['低空'][0][i],data['低空'][1][j],
                              data['蓝水面'][0][i],data['蓝水面'][1][j],width))
        out['matched'][str(width)]=describe(rows,
            ['mass','bins','sky_Y','sky_C','sky_H','sky_dY','water_Y','water_C',
             'water_H','water_dY','sky_minus_water_dY'])
    return out

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    group=parser.add_mutually_exclusive_group()
    group.add_argument('--fetch',action='store_true')
    from pathlib import Path
    group.add_argument('--folder',type=Path)
    parser.add_argument('--verify',action='store_true')
    args=parser.parse_args()
    online=args.fetch or args.folder
    old=None if online and not args.verify else json.loads(REPORT.read_text(encoding='utf8'))
    data=run(args.folder) if online else old
    for v in data['matched'].values():
        assert all(lo<=val<=hi for val,lo,hi in v.values())
        assert abs(v['sky_dY'][0]-v['water_dY'][0]-v['sky_minus_water_dY'][0])<=.00011
    for k,v in data['regions'].items():
        assert tuple(v['rect'])==sky['boxes'][k]
        assert 0<=v['C_ge_4_S_le_minus_half'][0]<=v['C_up_S_down'][0]<=v['n']
    if online and not args.verify:
        print(json.dumps(data,ensure_ascii=False,indent=1,allow_nan=False))
    elif online:
        if json.dumps(old,ensure_ascii=False)!=json.dumps(data,ensure_ascii=False):
            raise ValueError('different pixel statistics')
        print('B6 and B7 remeasured and verified')
    else:
        print('B6/B7 structure and arithmetic verified offline')

if __name__=='__main__':
    main()
