"""Read-only pixel probes on PhotoFleem's public mobile tutorial. No image output."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import io
import itertools
import json
from pathlib import Path
import urllib.request

HERE = Path(__file__).resolve().parent
FILES = json.loads((HERE / 'sources.json').read_text(encoding='utf-8'))['files']
RESULTS = HERE / 'results.json'

# Translation and scale from the chosen reference panel to each composite JPEG.
# Parameters were fitted to the pictured scene, excluding the controls.
STORE = {
    '01A': [-.046, 69.662, 1.43267, 1.43214], '01B': [564.059, 15.808, 1.43248, 1.43188],
    '02A': [0,16.010,1,1.00199], '02B': [354.227,16.203,1.00005,1.00129],
    '02C': [701.921,16.203,1.00007,1.00129],
    '03A': [-.019,25.072,1.43243,1.43169], '03B': [564.064,.559,1.43239,1.43208],
    '04A': [0,0,1,1], '04B': [350.469,-.013,1.00003,1.00005],
    '04C': [701.889,.005,1.00007,1], '05': [-.035,26.978,1.53239,1.53185],
}
STREET = {
    '12': [.008,6.396,1.07405,1.07381],
    '13A': [.113,14.640,.55653,.55684], '13B': [256.093,14.691,.55660,.55673],
    '13C': [512.085,14.708,.55664,.55668], '13D': [768.102,14.685,.55658,.55672],
    '14A': [0,0,1,1], '14B': [564.091,-.027,1,1.00009],
    '15A': [.043,24.452,1,.99999], '15B': [564.189,24.514,1.00005,.99987],
}
SHOP_BOXES = {
    '衣摆': [128,309,181,319], '左袖': [111,233,126,253],
    '右衣片': [167,259,177,303], '立式橙牌': [22,299,46,341],
    '左腿亮面': [129,340,140,367], '右腿': [155,345,165,375],
    '膝下': [155,396,166,419], '面部': [146,165,164,185],
    '浅蓝贴': [5,233,27,263], '深蓝贴': [258,246,279,271],
    '浅灰反光': [16,48,54,102], '底部灰板': [264,320,295,345],
}
STREET_BOXES = {
    '远处平路': [255,165,361,193], '右上路面': [344,230,431,311],
    '前景路面': [347,430,435,524], '墙面': [19,231,59,256],
    '条纹上衣': [252,366,296,433], '腿部': [166,410,189,426],
    '前臂': [285,461,296,518], '头发': [211,364,229,384],
}
# Pixel positions of state dots below controls, in composite coordinates.
# The light panels scroll horizontally in 02C, 13C, and 13D.
DOTS = {
    '02': [(94,593),(150,593),(207,593),(448,593),(505,593),(562,593),
           (772,593),(828,593),(885,593)],
    '03': [(68,850),(150,850),(230,850),(311,850),(392,850),(730,850),(865,850)],
    '04': [(87,592),(167,592),(248,592),(437,592),(518,592),(598,592),
           (789,592),(870,592),(950,592)],
    '05': [(72,911),(160,911),(246,911),(333,911),(420,911)],
    '13': [(x+offset,478) for offset in [0,256,493,749] for x in [75,120,166,211]],
    '14': [(165,853),(302,853),(729,853),(866,853)],
    '15': [(68,855),(149,855),(231,855),(313,855),(391,855),
           (632,855),(713,855),(795,855),(877,855),(955,855)],
}
METRICS = ['R','G','B','Y','D','G-B','N']
SHIFTS = [(0,0)] + [v for v in itertools.product([-1,0,1],repeat=2) if v!=(0,0)]

def fetch(key):
    spec = FILES[key]
    if not spec['url'].startswith('https://live.staticflickr.com/65535/'):
        raise ValueError('Unexpected image host')
    with urllib.request.urlopen(spec['url'],timeout=22) as response:
        blob = response.read(1000000)
    if hashlib.sha256(blob).hexdigest() != spec['sha256']:
        raise ValueError(f'Image {key} has changed')
    with Image.open(io.BytesIO(blob)) as img:
        if list(img.size)!=spec['size'] or img.mode!='RGB':
            raise ValueError(f'Dimensions or mode changed for {key}')
        return np.array(img)

def bounds(box, affine):
    dx,dy,sx,sy=affine
    x0,y0,x1,y1=box
    return [round(x0*sx+dx),round(y0*sy+dy),round(x1*sx+dx),round(y1*sy+dy)]

def sample(image, box, shift):
    x0,y0,x1,y1=box
    i,j=shift
    a=image[y0+j:y1+j,x0+i:x1+i].astype(float)
    rgb=a.mean(axis=(0,1))
    y=a @ [.2126,.7152,.0722]
    spread=(a.max(2)-a.min(2)).mean()
    n=(np.abs(np.diff(y,axis=0)).sum()+np.abs(np.diff(y,axis=1)).sum())/(2*y.size-sum(y.shape))
    return [*rgb,y.mean(),spread,rgb[1]-rgb[2],n]

def probe(images, screens, regions):
    out={}
    for label,box in regions.items():
        page={}
        for key,trans in screens.items():
            r=bounds(box,trans)
            readings=np.array([sample(images[key[:2]],r,shift) for shift in SHIFTS])
            page[key]=[r,readings[0].round(3).tolist(),
                       readings.min(0).round(3).tolist(),readings.max(0).round(3).tolist()]
        out[label]=page
    return out

def fit_scales(images):
    """Optional audit of coordinates. Only sparse luminance probes are interpolated."""
    from scipy.optimize import least_squares
    from scipy.ndimage import map_coordinates

    def estimate(reference, limits, guesses):
        ref = images[reference] @ np.array([.2126, .7152, .0722])
        x0,y0,x1,y1 = limits
        yy,xx = np.mgrid[y0:y1:3, x0:x1:3]
        y,x = yy.ravel(),xx.ravel()
        target = ref[y,x]
        for key,dx,dy,scale in guesses:
            src = images[key[:2]] @ np.array([.2126,.7152,.0722])

            def error(t):
                a,b,c,d = t
                xy = [(y+.5)*d+b-.5, (x+.5)*c+a-.5]
                values = map_coordinates(src,xy,order=1)
                return values - values.mean() - (target-target.mean())

            fit = least_squares(error,[dx,dy,scale,scale],loss='soft_l1',
                                f_scale=8,ftol=1e-5,max_nfev=25)
            print(key,fit.x.round(5),np.percentile(abs(fit.fun),[50,75,95]).round(2))

    estimate('04',(9,102,311,443),[
        ('01A',0,69,460/321),('01B',564,15,460/321),('02A',0,16,1),
        ('02B',354,16,1),('02C',702,16,1),('03A',0,24,460/321),
        ('03B',564,0,460/321),('04B',350,0,1),('04C',702,0,1),('05',0,26,492/321)])
    estimate('14',(9,143,450,571),[
        ('12',0,6,494/460),('13A',0,15,256/460),('13B',256,15,256/460),
        ('13C',512,15,256/460),('13D',768,15,256/460),('14B',564,0,1),
        ('15A',0,24,1),('15B',564,24,1)])

def measure(fit=False):
    with ThreadPoolExecutor(max_workers=3) as pool:
        images=dict(zip(FILES,pool.map(fetch,FILES)))
    if fit:
        fit_scales(images)
    dots={}
    for key, coords in DOTS.items():
        dots[key]=[]
        for x,y in coords:
            tile=images[key][y-7:y+8,x-4:x+5]
            dots[key].append([x,y,*tile.max((0,1)).tolist()])
    return dict(metrics=METRICS,shop=probe(images,STORE,SHOP_BOXES),
                street=probe(images,STREET,STREET_BOXES),dots=dots)

def check(data):
    if data['metrics']!=METRICS or set(data['dots'])!=set(DOTS):
        raise ValueError('Missing headers')
    for name,transforms,regions in [('shop',STORE,SHOP_BOXES),('street',STREET,STREET_BOXES)]:
        for label,box in regions.items():
            for key,trans in transforms.items():
                r,v,lo,hi=data[name][label][key]
                w,h=FILES[key[:2]]['size']
                if r!=bounds(box,trans) or not (1<=r[0]<r[2]<w and 1<=r[1]<r[3]<h):
                    raise ValueError((name,label,key,'bounds'))
                if not (len(v)==len(lo)==len(hi)==len(METRICS) and all(a<=b<=c for a,b,c in zip(lo,v,hi))):
                    raise ValueError((name,label,key,'values'))
    for key,coords in DOTS.items():
        if [tuple(row[:2]) for row in data['dots'][key]]!=coords:
            raise ValueError(f'Dot positions differ for {key}')

def show(data):
    for group,panels,metric in [('shop',['03B','04A','04B','04C'],'D'),
                                ('street',['14A','14B','15A','15B'],'N')]:
        m=METRICS.index(metric)
        print(group,metric,*panels)
        for label,records in data[group].items():
            values=[records[k] for k in panels]
            print(label,*(round(r[1][m],2) for r in values))
            for i in range(1,len(values)):
                prev,cur=values[i-1:i+1]
                print(' ',panels[i-1],panels[i],round(cur[1][m]-prev[1][m],2),
                      [round(cur[2][m]-prev[3][m],2),round(cur[3][m]-prev[2][m],2)])

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--fetch', action='store_true',help='Remeasure the original, hash-checked JPEGs in memory')
    parser.add_argument('--fit', action='store_true',help='With --fetch, repeat sparse alignment (requires scipy)')
    parser.add_argument('--json', action='store_true',help='Print machine-readable results')
    args=parser.parse_args()
    if args.fit and (not args.fetch or args.json):
        parser.error('--fit requires --fetch and is incompatible with --json')
    if args.fetch:
        import numpy as np
        from PIL import Image
        data=measure(args.fit)
    else:
        data=json.loads(RESULTS.read_text(encoding='utf-8'))
    check(data)
    if args.json:
        print(json.dumps(data,ensure_ascii=False,separators=(',',':')))
    else:
        show(data)
        if args.fetch and RESULTS.exists() and data!=json.loads(RESULTS.read_text(encoding='utf-8')):
            raise ValueError('Fresh values differ from archived measurements')
