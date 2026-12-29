"""Read the cited public screenshots, verify bytes and measure native-grid regions.
No image is written. Python 3.10+, NumPy, Pillow and curl for --fetch.
"""
import argparse
from hashlib import sha256
from io import BytesIO
from itertools import product
import json
from pathlib import Path
import subprocess
import sys

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
SOURCES = json.loads((HERE / 'sources.json').read_text(encoding='utf8'))
READINGS = HERE / 'readings.json'
WEIGHTS = np.array([.2126,.7152,.0722])
FIELDS = ['R','G','B','Y','C','B-R','S%','L%','(R+B)/2-G']
# Coordinates below are half-open pixel edges. No interpolation.
# Sky: B6 is 624x832 starting at (138,199). B2..5 render width 900,
# B5 covers the skirt and overlays a slider near the lower edge.
wide = (900/624, -138*900/624, 15-199*900/624)
full = (1000/624, -138*1000/624, -199*1000/624)
sky = dict(
    ref='B6',
    positions={'B1':full, 'B2':wide,'B3':wide,'B4':wide,'B5':wide,'B6':(1,0,0),'B7':(1,0,0)},
    boxes={
        '高空':(272,251,346,303), '云层':(175,355,270,426), '低空':(166,555,289,603),
        '远树':(199,652,271,685), '蓝水面':(161,834,229,861),
        '树影':(202,746,263,771), '深发':(292,795,313,855),
        '上衣':(294,930,339,954), '草地':(522,931,619,958)
    },
    anchors=[(296,346),(445,381),(590,343),(542,567),(251,634),(339,622),
             (619,589),(456,636),(188,781),(304,776),(407,854),(354,933)],
    pairs=['B1 B2','B2 B3','B3 B4','B4 B5','B5 B6','B6 B7','B4 B6','B4 B7','B1 B7'])
# T3 and T1-right display the same width. T2 contains a four-way comparison.
skin = dict(
    ref='T3',
    positions={'T1':(1,551,57),'T2a':(.5,0,0),'T2b':(.5,236.5,0),
               'T2c':(.5,0,512),'T2d':(.5,236.5,512),'T3':(1,0,0)},
    boxes={
        '脸颊':(217,276,241,293),'颈部':(237,359,269,372),
        '左侧前臂':(113,456,143,556),'右侧前臂':(356,382,397,422),
        '头发':(145,196,198,210),'粉衫':(198,407,281,440),
        '白背带裤':(266,477,318,507),'灰背景':(10,310,74,390),
    },
    anchors=[(166,297),(208,265),(225,326),(256,220),(317,292),(106,303),
             (117,419),(245,475),(344,555),(272,657),(394,451),(143,583)],
    pairs=['T1 T2a','T1 T2b','T1 T2c','T1 T2d','T2b T2c','T2b T2d','T2b T3','T1 T3'])
SCENES={'sky':sky,'skin':skin}

def read_file(key, spec, folder):
    if folder:
        payload=(folder / f'{key}.jpg').read_bytes()
    else:
        if not spec['url'].startswith(('https://bj.bcebos.com/exp-picture/','https://photofleem.com/wp-content/')):
            raise ValueError('unrecognized source')
        payload=subprocess.run(['curl','--proto','=https','-fsS','--max-time','70',
             '--retry','1','--max-filesize','1800000',spec['url']],check=True,capture_output=True).stdout
    if len(payload)!=spec['bytes'] or sha256(payload).hexdigest()!=spec['sha256']:
        raise ValueError(f'{key}: byte count or SHA-256 changed')
    with Image.open(BytesIO(payload)) as im:
        if im.mode!='RGB' or list(im.size)!=spec['size']:
            raise ValueError(f'{key}: unexpected size or mode')
        return np.array(im)

def map_box(box, transform):
    s,x,y=transform
    return [round(s*a+b) for a,b in zip(box,(x,y,x,y))]

def reg_check(ref, target, transform, anchors):
    """Search the nearest native-grid luminance pattern, using edge coordinates."""
    s,dx,dy=transform
    r=10 if s<1 else 14
    oy,ox=np.mgrid[-r:r+1,-r:r+1]
    hits=[]
    for x,y in anchors:
        x2=int(round((x+.5)*s+dx-.5))
        y2=int(round((y+.5)*s+dy-.5))
        # Inverse map native pixel centres to the containing reference pixel.
        u=np.floor((x2+ox+.5-dx)/s).astype(int)
        v=np.floor((y2+oy+.5-dy)/s).astype(int)
        a=ref[v,u]
        a=a-a.mean()
        trials=[]
        for i,j in product(range(-4,5), repeat=2):
            b=target[y2+j+oy,x2+i+ox]
            b=b-b.mean()
            denom=np.sqrt(np.sum(a*a)*np.sum(b*b))
            if denom>0:
                trials.append((float(np.sum(a*b)/denom),i,j))
        score,ix,iy=max(trials)
        hits.append([x,y,x2,y2,ix,iy,round(score,5)])
    return hits

def stats(rgb,box):
    x,y,X,Y=box
    if not (0<=x<X<=rgb.shape[1] and 0<=y<Y<=rgb.shape[0]):
        raise ValueError(f'outside raster: {box}')
    data=rgb[y:Y,x:X].astype(float)
    high,low=data.max(axis=-1),data.min(axis=-1)
    c=high-low
    den=255-np.abs(high+low-255)
    s=np.divide(100*c, den, out=np.zeros_like(c), where=den!=0)
    r,g,b=data.mean(axis=(0,1))
    return np.array([r,g,b,np.dot([r,g,b],WEIGHTS),c.mean(),b-r,s.mean(),
                     (high+low).mean()/5.10,(r+b)/2-g])

def jitter_stats(rgb,box,radius):
    offsets=product(range(-radius,radius+1),repeat=2)
    all_stats=np.stack([stats(rgb,[x+dx for x,dx in zip(box,(i,j,i,j))]) for i,j in offsets])
    return (all_stats[len(all_stats)//2],all_stats.min(axis=0),all_stats.max(axis=0))

def rounded(x):
    return np.round(x,4).tolist()

def end_pair(a,b):
    # 600x816, excluding the black frame, toolbars and slider.
    a=a[207:1023,150:750].astype(float)
    b=b[207:1023,150:750].astype(float)
    absdiff=np.abs(b-a)
    dy=(b-a) @ WEIGHTS
    dc=np.ptp(b,axis=-1)-np.ptp(a,axis=-1)
    mx=absdiff.max(axis=-1)
    out={'rect':[150,207,750,1023],'n':int(mx.size),
         'pixels_max_channel_absdiff_gt':{str(v):int(np.sum(mx>v)) for v in [0,2,4,8,16]},
         'mean_abs_rgb_per_channel':round(float(absdiff.mean()),5)}
    for name,vals in [('delta_y',dy),('delta_c',dc)]:
        out[name]={'mean':round(float(vals.mean()),5),
                   'mean_abs':round(float(np.abs(vals).mean()),5),
                   'abs_p50_p90_p99':rounded(np.percentile(np.abs(vals),[50,90,99]))}
    return out

def marker_stats(rgb):
    result={}
    for x,label in [(450,'saturation'),(670,'lightness')]:
        patch=rgb[1440:1454,x-7:x+7].astype(int)
        result[label]={'rect':[x-7,1440,x+7,1454],
                       'red_px':int(np.sum((patch[:,:,0]-patch[:,:,1]>65)&(patch[:,:,0]>160))),
                       'pale_px':int(np.sum((np.ptp(patch,axis=-1)<25)&(patch.min(axis=-1)>130)))}
    return result

def measure(scene,folder):
    cfg=SCENES[scene]
    src=SOURCES[scene]
    nd={}
    for key,spec in src['figures'].items():
        print(f'{key} {spec["bytes"]}',file=sys.stderr,flush=True)
        nd[key]=read_file(key,spec,folder)
    ref=nd[cfg['ref']] @ WEIGHTS
    out={'metrics':FIELDS,'reference':cfg['ref'],'positions':{},'landmarks':{},
         'landmark_fields':['refX','refY','predictedX','predictedY','dx','dy','NCC'],
         'regions':{}}
    for label,trans in cfg['positions'].items():
        # 2 pixels on both larger rasters and 1 on the half-size T2 panels.
        radius=1 if trans[0]<1 else 2
        out['positions'][label]={'raster':label[:2],'scale_dx_dy':list(trans),'radius':radius}
        if label!=cfg['ref']:
            out['landmarks'][label]=reg_check(ref,nd[label[:2]] @ WEIGHTS,trans,cfg['anchors'])
    for region,box in cfg['boxes'].items():
        result={'windows':{},'pairs':{}}
        vals={}
        for label,trans in cfg['positions'].items():
            rect=map_box(box,trans)
            vals[label]=jitter_stats(nd[label[:2]],rect,out['positions'][label]['radius'])
            result['windows'][label]={'rect':rect,'mean':rounded(vals[label][0])}
        for pair in cfg['pairs']:
            a,b=(vals[t] for t in pair.split())
            result['pairs'][pair]={'delta':rounded(b[0]-a[0]),
                    'min':rounded(b[1]-a[2]),'max':rounded(b[2]-a[1])}
        out['regions'][region]=result
    if scene=='sky':
        out['same_window_B6_B7']=end_pair(nd['B6'],nd['B7'])
        out['status_dots']={k:marker_stats(nd[k]) for k in ['B6','B7']}
    return out

def check(scene,data):
    cfg=SCENES[scene]
    assert data['metrics']==FIELDS and set(data['positions'])==set(cfg['positions'])
    assert set(data['regions'])==set(cfg['boxes'])
    for name,region in data['regions'].items():
        assert set(region['windows'])==set(cfg['positions']) and set(region['pairs'])==set(cfg['pairs'])
        windows=region['windows']
        for label,w in windows.items():
            assert map_box(cfg['boxes'][name],cfg['positions'][label])==w['rect']
            assert len(w['mean'])==len(FIELDS)
        for pair,entry in region['pairs'].items():
            a,b=(np.asarray(windows[t]['mean']) for t in pair.split())
            d=np.asarray(entry['delta'])
            assert np.max(np.abs(b-a-d))<=.000101
            assert np.all(entry['min']<=d) and np.all(d<=entry['max'])

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    method=parser.add_mutually_exclusive_group()
    method.add_argument('--fetch',action='store_true',help='read public images without saving')
    method.add_argument('--folder',type=Path,help='read local B1.jpg etc.')
    parser.add_argument('--scene',choices=list(SCENES))
    parser.add_argument('--verify',action='store_true',help='also compare new measurements to readings.json')
    args=parser.parse_args()
    new=args.fetch or args.folder
    prev={} if new and not args.verify else json.loads(READINGS.read_text(encoding='utf8'))
    result={}
    for scene in ([args.scene] if args.scene else SCENES):
        data=measure(scene,args.folder) if new else prev[scene]
        check(scene,data)
        if new and args.verify and prev[scene]!=data:
            raise ValueError(f'{scene}: values differ from distributed readings')
        result[scene]=data
    if new and not args.verify:
        print(json.dumps(result,ensure_ascii=False,indent=1,allow_nan=False))
    else:
        print(('Remeasured and verified' if new else 'Offline structure and arithmetic verified'),
              ', '.join(result))

if __name__=='__main__':
    main()
