"""Read only original public screenshot files named <source ID>.<extension>."""
import argparse
import hashlib
import io
import json
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parent
SOURCES = json.loads((ROOT / "sources.json").read_text("utf-8"))
SMALL = {
    "左侧面颊": [82,350,91,358], "右侧面颊": [232,357,240,366],
    "黑西服": [195,428,225,468], "亮裙褶": [276,440,295,466],
    "白灯芯": [363,343,380,360], "顶棚": [226,184,306,219],
    "红地毯": [291,542,332,595],
}
LARGE = {
    "左侧面颊": [164,603,181,620], "右侧面颊": [465,617,481,637],
    "左侧手臂": [313,758,333,803], "黑西服": [388,755,456,849],
    "亮裙褶": [553,784,591,837], "白灯芯": [725,591,760,624],
    "顶棚": [452,272,613,343], "红地毯": [583,989,664,1093],
    "远处窗帘": [660,667,682,685],
}
FILTERS = {
    "左侧面颊": [156,261,198,294], "右侧面颊": [275,272,310,307],
    "头发": [127,388,168,463], "白外套": [383,405,438,469],
    "左墙": [30,260,77,326], "右墙": [409,84,450,213], "唇": [209,338,258,364],
}
CANON = {
    "脸颊": [210,161,238,186], "白领": [221,237,239,252],
    "黑外套": [47,312,77,340], "发丝": [142,253,170,325],
    "窗面": [72,87,108,144], "草坪": [21,179,57,211], "右侧白围栏": [319,213,348,230],
}
ENHANCER = {
    "眼睛": [335,270,427,325], "面颊": [341,334,398,380],
    "耳环": [468,433,514,487], "肩部": [327,629,415,698],
    "蓝天": [47,112,179,231], "石墙": [91,461,195,555],
}
TEXT = {
    "K12_25": {"亮度":[101,739,130,756], "对比":[168,739,198,756],
               "曝光":[233,739,262,756], "AI曝光":[298,739,340,756]},
    "K12_26": {"单三角":[49,1483,116,1511], "加线三角":[313,1483,378,1511],
               "降噪":[446,1483,551,1511], "颗粒":[600,1483,645,1511]},
    "K12_27": {"加线三角":[214,1483,280,1511], "降噪":[349,1483,452,1511],
               "颗粒":[505,1483,545,1511], "色散":[634,1483,680,1511]},
    "K12_28": {"自然光":[88,1483,152,1511], "低光图标":[221,1483,286,1511],
               "逆光":[363,1483,413,1511], "灯泡低光":[500,1483,568,1511],
               "校正":[609,1483,695,1511]},
    "M146_4": {"Original":[145,1388,226,1417], "Ultra HD":[331,1388,427,1417],
               "AI UHD":[527,1388,602,1417]},
    "M146_5": {"Original":[144,1357,227,1392], "Ultra HD":[331,1357,427,1392],
               "AI UHD":[527,1357,602,1392]},
    "M146_6": {"Original":[144,1394,227,1421], "Ultra HD":[331,1394,427,1421],
               "AI UHD":[527,1394,602,1421]},
}
# Both coordinates and displacements are expressed in pixels of the published images.
PAIRS = [
    ("K12_24","K12_25",[9,97,377,619],(0,-48),SMALL,"tone"),
    ("K12_26","K12_27",[24,85,747,1198],(0,0),LARGE,"texture"),
    ("K12_27","K12_28",[24,85,747,1198],(0,0),LARGE,"tone"),
    ("K22_9","K22_11",[6,7,459,594],(0,0),FILTERS,"tone"),
    ("M91_10","M91_10",[38,10,334,490],(377,0),CANON,"tone"),
    ("M146_5","M146_6",[20,87,735,1050],(0,1),ENHANCER,"texture"),
]


def decode(key, data):
    ref = SOURCES[key]
    if hashlib.sha256(data).hexdigest() != ref["sha256"]:
        raise ValueError(f"{key} changed. Reinspect the published screenshot.")
    with Image.open(io.BytesIO(data)) as im:
        if list(im.size) != ref["size"]:
            raise ValueError(f"{key} unexpected size")
        return np.asarray(im.convert("RGB"))


def yprime(rgb):
    return np.dot(rgb.astype(float), np.array([0.2126, 0.7152, 0.0722]))


def crop(arr, box, shift=(0,0)):
    x0,y0,x1,y1 = box
    dx,dy = shift
    if not (0 <= x0+dx < x1+dx <= arr.shape[1] and 0 <= y0+dy < y1+dy <= arr.shape[0]):
        raise ValueError("Measurement outside image")
    return arr[y0+dy:y1+dy, x0+dx:x1+dx]


def gradient(rgb):
    y = yprime(rgb)
    return np.stack((y[1:-1,2:] - y[1:-1,:-2], y[2:,1:-1] - y[:-2,1:-1]),2).clip(-12,12)


def registration(a,b,window,shift):
    g,h = gradient(a),gradient(b)
    x,y,x1,y1 = window
    mx,my = (x+x1)//2, (y+y1)//2
    windows = [window]+[[u,v,w,z] for u,w in [(x,mx),(mx,x1)] for v,z in [(y,my),(my,y1)]]
    output = []
    for win in windows:
        rect = [v-1 for v in win]
        p = crop(g,rect)
        norm_sq = np.square(p).sum()
        ranked = []
        for dx in range(shift[0]-3,shift[0]+4):
            for dy in range(shift[1]-3,shift[1]+4):
                q = crop(h,rect,(dx,dy))
                sim = np.sum(p*q) / np.sqrt(norm_sq*np.square(q).sum())
                ranked.append([round(float(sim),6),dx,dy])
        best,second = sorted(ranked,reverse=True)[:2]
        if tuple(best[1:]) != shift:
            raise ValueError(f"{win} displaced. Check alignment.")
        output.append({"box":win, "best":best, "second":second})
    return output


def texture(y,k):
    return (np.abs(y[k:] - y[:-k]).mean()+np.abs(y[:,k:] - y[:,:-k]).mean())/2


def compare(a,b,box,shift,mode):
    shifted = [(i,j) for i in range(-2,3) for j in range(-2,3)]
    f = [yprime(crop(a,box,(i,j))) for i,j in shifted]
    g = [yprime(crop(b,box,(i+shift[0],j+shift[1]))) for i,j in shifted]
    out = {"box":box}
    if mode == "texture":
        for k in (1,6):
            p,q = [[texture(z,k) for z in arr] for arr in (f,g)]
            out["D"+str(k)] = [round(float(v),3) for v in (p[12],q[12],min(q)-max(p),max(q)-min(p))]
    else:
        deltas = [np.median(new-old) for old in f for new in g]
        out["Y"] = [round(float(v),2) for v in (np.median(f[12]),np.median(g[12]),deltas[312],min(deltas),max(deltas))]
        out["R-B"] = []
        for z in (crop(a,box),crop(b,box,shift)):
            out["R-B"].append(round(float(np.median(z[:,:,0].astype(float)-z[:,:,2])),2))
    return out


def inspect_ui(key, a):
    out = {}
    for name,box in TEXT.get(key,{}).items():
        c = crop(a,box).astype(int)
        red = c[:,:,0] - c[:,:,1:].max(2)
        out[name] = {"box":box, "red":[int((red>v).sum()) for v in (20,35,50)]}
    if key in ("K22_9","K22_11"):
        for y in (692,693,694):
            for threshold in (90,240):
                dark = yprime(a[y,130:393]) < threshold
                out[f"track_{y}_{threshold}"] = (np.flatnonzero(np.diff(np.r_[False,dark,False]))+130).tolist()
    if key in ("K12_26","K12_27","K12_28"):
        rgb = crop(a,LARGE["白灯芯"])
        out["lamp250"] = [round(float((func(rgb,axis=2)>=250).mean()*100),2) for func in (np.min,np.max)]
    return out


def run(read):
    result = {"ui":{}, "pairs":{}}
    # Photos reside only in memory. Verify the four reference-only images as well.
    needed = {k for pair in PAIRS for k in pair[:2]}|set(TEXT)
    for key in sorted(set(SOURCES)-needed):
        decode(key,read(key))
    previous = None
    last = None
    for one,two,window,shift,boxes,mode in PAIRS:
        a = previous if last == one else decode(one,read(one))
        b = a if one == two else decode(two,read(two))
        for key,img in ((one,a),(two,b)):
            info = inspect_ui(key,img)
            if info:
                result["ui"][key] = info
        result["pairs"][one+"-"+two] = {
            "alignment":registration(a,b,window,shift),
            "regions":{n:compare(a,b,box,shift,mode) for n,box in boxes.items()},
        }
        previous,last = b,two
    for key in sorted(set(TEXT)-result["ui"].keys()):
        result["ui"][key] = inspect_ui(key,decode(key,read(key)))
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()

    def read_file(key):
        paths = [p for p in args.folder.glob(key+".*") if p.suffix.lower() in {".png",".jpg",".jpeg",".webp"}]
        if len(paths)!=1:
            raise ValueError("Expected one unchanged screenshot for "+key)
        return paths[0].read_bytes()

    observed = run(read_file)
    if args.check:
        if json.loads((ROOT/"observed.json").read_text("utf-8")) != observed:
            raise SystemExit("Measurements differ. Check decoder and source data.")
        print(f"Matched {len(SOURCES)} public images, {len(observed['pairs'])} comparisons.")
    else:
        print(json.dumps(observed,ensure_ascii=False,indent=2))
