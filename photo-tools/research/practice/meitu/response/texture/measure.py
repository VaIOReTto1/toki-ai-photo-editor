"""同图对照复核。默认离线检查清单，--fetch 读取公开配图，--folder 读取本地复核图。
不生成、缓存或导出图片，数据仅写到标准输出。"""
import argparse
import hashlib
import io
import json
import re
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent
IMAGE = re.compile(r'https://(?:bj\.bcebos\.com/exp-picture|exp-picture\.cdn\.bcebos\.com)/[0-9a-f]{40}\.jpg')
FILENAME = re.compile(r'[a-z]+-[1-9]\.jpg')
ADJACENT = [(0,0),(-1,0),(1,0),(0,-1),(0,1)]


def require(valid, detail):
    if not valid:
        raise ValueError(detail)


def validate(db):
    used = set()
    ids = set()
    for filename, info in db['files'].items():
        require(FILENAME.fullmatch(filename) and IMAGE.fullmatch(info['url']), filename)
        require(re.fullmatch('[a-f0-9]{64}', info['sha256']), filename)
        require(0 < info['length'] <= 5_000_000, filename)
    for row in db['trials']:
        label = row['id']
        require(label not in ids, label)
        ids.add(label)
        require(row['kind'] in ('context','mixed') and row['source'] in db['sources'], label)
        require(len(row['files']) == 2 and len(row['shift']) == 2, label)
        require(all(type(i) is int for i in row['shift']), label)
        require(all(len(mark) == 5 and mark[-1] > 0 for mark in row['omit']), label)
        used.update(row['files'])
        for i, name in enumerate(row['files']):
            info = db['files'][name]
            require(name == f"{row['source']}-{info['step']}.jpg", name)
            dx,dy = row['shift'] if i else (0,0)
            width,height = info['size']
            for x,y,w,h in [row['box'],*row['patches'].values()]:
                require(w>15 and h>15 and 0<=x+dx<=width-w and 0<=y+dy<=height-h, (label,x,y,w,h))
        require(db['files'][row['files'][0]]['step']+1 == db['files'][row['files'][1]]['step'], label)
    require(used==set(db['files']), '未使用的配图')
    require(len({f['sha256'] for f in db['files'].values()})==len(used), '发现重复截图')
    for earlier in db['trials']:
        for later in db['trials']:
            if earlier['files'][1] != later['files'][0]:
                continue
            dx,dy = earlier['shift']
            for name,box in {'box':earlier['box'],**earlier['patches']}.items():
                x,y,w,h = box
                target = later['box'] if name=='box' else later['patches'][name]
                require([x+dx,y+dy,w,h]==target, '前后取样区域不连续 '+name)
            require(not earlier['omit'] and not later['omit'], '跨三帧须复查排除区域')


def read(item, folder):
    from PIL import Image
    name, info = item
    if folder is None:
        buf = subprocess.check_output(['curl','-q','-fsS','--proto','=https','--max-time','30',
                                       '--max-filesize','5000000',info['url']])
    else:
        buf = (folder / name).read_bytes()
    require(len(buf) == info['length'] and hashlib.sha256(buf).hexdigest()==info['sha256'], name+' 文件有变化，停止复核')
    with Image.open(io.BytesIO(buf)) as image:
        require(image.format in ('JPEG','PNG') and list(image.size)==info['size'], name+' 尺寸或格式有变化')
        rgb = np.asarray(image.convert('RGB'),dtype=np.float64)
    y = .2126*rgb[:,:,0]+.7152*rgb[:,:,1]+.0722*rgb[:,:,2]
    return name, (rgb,y)


def grid(box, step, marks, inset=7):
    x0,y0,w,h = box
    y,x = np.mgrid[y0+inset:y0+h-inset:step,x0+inset:x0+w-inset:step]
    keep = np.ones_like(x,dtype=bool)
    for x1,y1,x2,y2,r in marks:
        vx,vy = x2-x1,y2-y1
        t = np.clip(((x-x1)*vx+(y-y1)*vy)/(vx*vx+vy*vy or 1),0,1)
        keep &= (x-x1-vx*t)**2+(y-y1-vy*t)**2 > r*r
    return x[keep],y[keep]


def gradient(yval,x,y):
    return np.concatenate((yval[y,x+3]-yval[y,x-3],yval[y+3,x]-yval[y-3,x]))


def alignment(a,b,row):
    x,y = grid(row['box'],4,row['omit'],9)
    dx,dy = row['shift']
    require(len(x)>100, row['id'])
    g = gradient(a,x,y)
    choices = []
    for u in range(-4,5):
        for v in range(-4,5):
            h = gradient(b,x+dx+u,y+dy+v)
            score = np.sum(h*g) / np.sqrt(np.sum(h*h)*np.sum(g*g))
            choices.append((float(score),dx+u,dy+v))
    choices.sort(reverse=True)
    a3 = max(score for score,u,v in choices if (abs(u-dx),abs(v-dy)) in ((0,3),(3,0)))
    return {'n':len(x),'top':[[round(s,5),u,v] for s,u,v in choices[:3]],'bestOffset3':round(a3,5)}


def detail(luma,x,y,d):
    center = 2*luma[y,x]
    return (abs(center-luma[y,x+d]-luma[y,x-d])+abs(center-luma[y+d,x]-luma[y-d,x]))/4


def q(data, prop=.5):
    return float(np.sort(data)[int(len(data)*prop)])


def rnd(numbers):
    return [round(float(v),3) for v in numbers]


def describe(a,b,xy,shift):
    rgb,luma = a
    rgb2,luma2 = b
    x,y = xy
    u,v = x+shift[0],y+shift[1]
    require(len(x)>=16,'取样不足')
    before,after = luma[y,x],luma2[v,u]
    p,r = rgb[y,x],rgb2[v,u]
    c0,c1 = np.ptp(p,axis=1),np.ptp(r,axis=1)
    moved = [q(luma2[v+dy,u+dx]-before) for dx,dy in ADJACENT]
    detail_means = []
    for d in (1,6):
        first = detail(luma,x,y,d).mean()
        second = [detail(luma2,u+dx,v+dy,d).mean() for dx,dy in ADJACENT]
        detail_means.append(rnd([first,second[0],min(second),max(second)]))
    return {'n':len(x),'Y':[rnd(q(z,k) for k in (.1,.5,.9)) for z in (before,after,after-before)],
            'C':rnd(q(z) for z in (c0,c1,c1-c0)), 'RGB': [rnd(q(z[:,i]) for i in range(3)) for z in (p,r)],
            'shiftY':rnd([min(moved),max(moved)]),'detail':detail_means}


def phase_check(a,b,row,box,step):
    """不改两图的相对位置，在同一区域试所有网格起点。"""
    x,y = grid(box,1,row['omit'])
    dx,dy = row['shift']
    u,v = x+dx,y+dy
    dY = b[v,u]-a[y,x]
    d1 = detail(b,u,v,1)-detail(a,x,y,1)
    d6 = detail(b,u,v,6)-detail(a,x,y,6)
    phases = []
    for j in range(step):
        for i in range(step):
            select = ((y % step)==j) & ((x % step)==i)
            phases.append([q(dY[select]),d1[select].mean(),d6[select].mean()])
    return {'all': [len(x),*rnd([q(dY),d1.mean(),d6.mean()])],
            'min':rnd(np.min(phases,axis=0)),'max':rnd(np.max(phases,axis=0))}


def analyze(frames,row):
    a,b = [frames[name] for name in row['files']]
    match = alignment(a[1],b[1],row)
    score,u,v = match['top'][0]
    require([u,v] == row['shift'] and score>=.85 and score>match['top'][1][0],
            f"{row['id']} 对齐未通过 {match}")
    regions = {label:describe(a,b,grid(box,2,row['omit']),row['shift'])
               for label,box in row['patches'].items()}
    for label,region in regions.items():
        region['phase'] = phase_check(a[1],b[1],row,row['patches'][label],2)
    main_grid = describe(a,b,grid(row['box'],4,row['omit']),row['shift'])
    main_grid['phase'] = phase_check(a[1],b[1],row,row['box'],4)
    return {'id':row['id'],'alignment':match,'grid':main_grid,'patches':regions}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument('--folder',type=Path,help='原始教程截图所在目录')
    modes.add_argument('--fetch',action='store_true',help='只读取清单内公开 JPEG/PNG，不保存图像')
    parser.add_argument('--check',action='store_true',help='和 observed.json 比较')
    parser.add_argument('--geometry',action='store_true',help='只输出配准检查')
    args = parser.parse_args()
    db = json.loads((ROOT/'sources.json').read_text(encoding='utf-8'))
    validate(db)
    if args.folder is None and not args.fetch:
        if args.check or args.geometry:
            parser.error('复测须提供 --folder 或 --fetch')
        print(f"清单通过，共 {len(db['sources'])} 篇图文、{len(db['files'])} 张配图、{len(db['trials'])} 组比较。未联网。")
        return
    global np
    import numpy as np
    with ThreadPoolExecutor(max_workers=2) as pool:
        frames = dict(pool.map(lambda item: read(item,args.folder), db['files'].items()))
    if args.geometry:
        for row in db['trials']:
            print(row['id'],alignment(*(frames[f][1] for f in row['files']),row))
        return
    data = [analyze(frames,row) for row in db['trials']]
    if args.check:
        require(data == json.loads((ROOT/'observed.json').read_text(encoding='utf-8')), '测量结果有差异')
        print(f"{len(frames)} 张配图与 {len(data)} 组测量均一致。")
    else:
        print(json.dumps(data,indent=2,ensure_ascii=False))


if __name__ == '__main__':
    main()
