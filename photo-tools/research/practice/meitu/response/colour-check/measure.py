"""Read original public JPEG/WebP images in memory, compare native pixels, emit only metrics.

Python 3.11+, NumPy and Pillow. Supply --input with files named as in
sources.json or --online to read the listed public HTTPS images using curl.
No image conversion, edits, registration resampling, output or cookies.
"""
import argparse
from functools import lru_cache
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
from subprocess import run

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parent
SOURCES = json.loads((ROOT / "sources.json").read_text())
Y = np.array([.2126, .7152, .0722])
IDENTITY = (1., 0, 0)
SCENES = {}

def record(key, stages, regions, landmarks, jitter=2, texture=False):
    SCENES[key] = stages, regions, landmarks, jitter, texture

record("bridge", [
    ("DCT15", IDENTITY, "上图，作者展示的起点"),
    ("DCT17", (.575, 276.5, -47), "打亮紫 +100，预览"),
    ("DCT15", (1, -51, 628), "下图，含蓝紫 HSL 与两层滤镜")
], {
    "高处蓝天": (100,115,248,182),
    "浅色云丝": (362,274,430,284),
    "桥下浅天": (115,397,280,471),
    "桥下近岸": (124,487,270,511),
    "猫额白毛": (428,445,526,461),
    "猫颊白毛": (408,501,445,536),
    "车蓬暗布": (588,313,706,484),
    "路面": (108,610,242,630)
}, [(640,112),(450,478),(510,478),(484,496),(325,465),(392,416),(560,414),(770,244),(870,304),(87,354),(150,362)])
record("sunset", [
    ("DCT19",IDENTITY,"左栏原色"),
    ("DCT19",(1,439,-9),"中栏调色后，六项合用"),
    ("DCT19",(1,896,-9),"右栏套滤镜，两层合用")
], {
    "上层天空": (40,25,315,107),
    "近地天空": (40,381,255,442),
    "猫颊白毛": (164,634,229,689),
    "猫胸白毛": (212,761,291,862),
    "鼻部": (88,640,107,653),
    "草地": (32,890,126,1026),
    "背包": (283,490,322,517)
}, [(150,612),(97,645),(105,510),(215,511),(346,482),(298,1114),(171,909),(61,977),(190,700),(50,1176)],4)
record("fabric",[
    ("DCT12",IDENTITY,"色温 −11"),
    ("DCT12",(1,0,432),"锐化 +30"),
    ("DCT12",(1,0,860),"清晰度 +26")
],{"布左":(58,10,237,43),"布中":(244,10,440,43),"布右":(454,10,651,43),"编织":(51,104,93,122)},[(160,23),(358,23),(542,23)],1,True)
record("bed",[
    ("DCT10",(1,0,t),u) for t,u in zip([0,215,424,637,851,1065],
    ["色温 −12","锐化 +71","清晰度 +31","对比度 +6","打亮 −11","亮度 0"])
],{"浅布":(135,9,304,24),"暗面":(31,56,78,65),"交界":(28,10,104,25)},[(57,17),(84,22),(241,16)],1,True)

for i,title,regions,landmarks in [
 (11,"bow",{"脸颊":(157,316,202,346),"唇":(246,392,280,402),"手指":(420,224,464,240),"发丝":(67,234,101,373),"白绒":(55,51,116,122),"浅格结":(392,496,479,558),"绒帽青点":(157,46,172,65),"绒帽红点":(148,94,164,110)},[(180,274),(300,256),(272,396),(399,562),(168,72),(323,146),(448,240)]),
 (13,"clips",{"脸颊":(218,276,257,307),"唇":(152,327,177,337),"上臂":(332,483,389,561),"发丝":(304,277,348,384),"墙面":(30,27,91,163),"肩带":(277,658,291,680),"薄荷夹":(300,124,324,139),"黄夹":(324,178,337,190)},[(154,222),(240,251),(161,321),(318,131),(320,201),(393,584),(60,231),(186,55)]),
 (15,"checks",{"脸颊":(222,321,265,362),"唇":(166,395,198,405),"颈侧":(186,479,238,531),"发丝":(337,377,375,461),"墙面":(401,125,438,247),"白衣":(370,602,419,650),"帽浅格":(212,106,229,125),"帽深格":(244,80,267,96)},[(148,282),(250,286),(181,392),(213,158),(241,96),(339,329),(183,601),(336,601)])
]:
    record(title, [(f"WEB{i}",IDENTITY,"同帖前一张"),(f"WEB{i+1}",IDENTITY,"同帖后一张")],regions,landmarks,1)

record("denim",[
    ("MTO9",IDENTITY,"左栏，饱和度 0"),
    ("MTO9",(1,272,0),"中栏，色温 +42"),
    ("MTO9",(1,544,0),"右栏，色调 +26，色温有标记")
],{
    "共同预览":(4,4,268,254),"额头":(127,42,153,53),"脸颊":(145,80,155,92),
    "发丝":(182,53,194,92),"围巾":(122,156,153,215),
    "浅墙":(12,13,72,53),"牛仔袖":(42,176,68,214),
    "青绿背景":(240,57,252,79),"暗背景":(230,144,256,173)
}, [(128,20),(130,50),(121,90),(133,106),(104,145),(195,174),(80,222),(38,179),(218,101),(235,68)],1)
record("sakura_excluded",[
    ("DMM154",IDENTITY,"左栏，未证实初始状态"),
    ("DMM154",(1,481,0),"右栏，有装饰，作者提及美颜滤镜和红色操作，具体作用范围未知")
],{
    "风衣左":(294,981,305,1038),"风衣右":(342,1009,354,1051),
    "白裙":(313,1005,328,1066),"绿草":(157,1220,212,1268),"浅路":(333,1169,403,1258)
},[(175,143),(130,666),(307,1020),(323,902),(280,1100),(268,680),(118,1227),(410,1227)],2)

@lru_cache(maxsize=4)
def load(key):
    source = SOURCES["images"][key]
    if ARGS.online:
        payload = run(["curl","--fail","--silent","--show-error","--proto","=https","--max-time","35","--max-filesize","1500000",source["src"]],capture_output=True,check=True).stdout
    else:
        payload = (ARGS.input / source["name"]).read_bytes()
    if len(payload) != source["size"] or sha256(payload).hexdigest() != source["sha256"]:
        raise ValueError(f"{key} public file changed")
    im = Image.open(BytesIO(payload))
    if im.mode!="RGB" or im.size != (source["width"],source["height"]):
        raise ValueError(f"{key} unexpected image size or mode")
    return np.asarray(im)

def locate(box, mapping):
    scale,x,y=mapping
    return [round(v*scale+d) for v,d in zip(box,[x,y,x,y])]

def geometry(stages, landmarks, small=False):
    """Coordinate-only match at native grid points in both images."""
    base = load(stages[0][0]) @ Y
    result=[]
    for key,prior,_ in stages[1:]:
        other=load(key) @ Y
        scale,dx,dy=prior
        radius = 9 if small else 13
        oy,ox=np.mgrid[-radius:radius+1,-radius:radius+1]
        hits=[]
        for x,y in landmarks:
            a=base[y+np.rint(oy/scale).astype(int),x+np.rint(ox/scale).astype(int)]
            a=a-a.mean()
            u=round(x*scale+dx)
            v=round(y*scale+dy)
            trial=[]
            for ty in range(v-4,v+5):
                for tx in range(u-4,u+5):
                    b=other[ty+oy,tx+ox]
                    b=b-b.mean()
                    denominator=np.sqrt(np.sum(a*a)*np.sum(b*b))
                    if denominator>0:
                        trial.append((float(np.sum(a*b)/denominator),tx,ty))
            best,xx,yy=max(trial)
            hits.append([x,y,xx,yy,round(best,4),xx-u,yy-v])
        result.append(hits)
    return result

def metrics(data,box,texture):
    x,y,X,Yend=box
    if not 0<=x<X<=data.shape[1] or not 0<=y<Yend<=data.shape[0]:
        raise ValueError(box)
    rgb=data[y:Yend,x:X].astype(float)
    yy=rgb @ Y
    c=np.ptp(rgb,axis=-1)
    values=[*rgb.mean(axis=(0,1)),yy.mean(),c.mean(),np.mean(rgb[:,:,0]-rgb[:,:,2]),np.mean(yy>=240)*100,np.mean((rgb[:,:,0]+rgb[:,:,2])/2-rgb[:,:,1])]
    if texture:
        values += [np.std(yy),np.abs(np.diff(yy,axis=0)).mean(),np.abs(np.diff(yy,axis=1)).mean()]
    return np.array(values)

def compare(stages, regions, landmarks, jitter, texture):
    fields=["R","G","B","Y","C","RminusB","percentY240","meanRBminusG"]+(["sdY","meanAbsDy","meanAbsDx"] if texture else [])
    out={"stages":stages,"metrics":fields,"jitter":jitter,"landmarks":geometry(stages,landmarks,texture),"regions":{}}
    for name,rect in regions.items():
        states=[]
        matrix=[]
        for k,m,_ in stages:
            b=locate(rect,m)
            x,y,X,t=b
            data=load(k)
            raw=metrics(data,b,texture)
            trials=np.stack([metrics(data,[x+i,y+j,X+i,t+j],texture)
                for i in range(-jitter,jitter+1) for j in range(-jitter,jitter+1)])
            states.append({"rect":b,"n":(X-x)*(t-y),"value":raw.round(4).tolist()})
            matrix.append((raw,trials.min(axis=0),trials.max(axis=0)))
        legs=[]
        for (a,lo,hi),(b,lo2,hi2) in zip(matrix,matrix[1:]):
            legs.append({"delta":(b-a).round(4).tolist(),"lo":(lo2-hi).round(4).tolist(),"hi":(hi2-lo).round(4).tolist()})
        out["regions"][name]={"states":states,"legs":legs}
    return out

def denim_check():
    im=load("MTO9")
    dots=[]
    for offset in [0,272,544]:
        dots.append({})
        for tag,x in zip(["Saturation","Warmth","Tint","HSL"],[28,76,125,173]):
            box=im[402:408,offset+x-3:offset+x+4]
            dots[-1][tag]=[int((box.max(axis=2)>64).sum()),box.max(axis=(0,1)).tolist()]
    columns=[im[4:254,offset+4:offset+268].astype(float) for offset in [0,272,544]]
    y=columns[0]@Y
    out={}
    for lo,hi in [(0,55),(55,110),(110,165),(165,220),(220,256)]:
        mask=(y>=lo)&(y<hi)
        if not mask.any(): continue
        rows=[]
        for photo in columns:
            pixels=photo[mask]
            r,g,b=pixels.mean(axis=0)
            rows.append([r,g,b,np.mean(pixels@Y),np.mean(np.ptp(pixels,axis=1)),r-b,(r+b)/2-g])
        out[str(lo)+"-"+str(hi)]={"n":int(mask.sum()), "stages":np.round(rows,4).tolist(),
            "legs":np.round(np.diff(rows,axis=0),4).tolist()}
    return {"dotBand":[402,408],"dotCenters":[28,76,125,173],"dots":dots,
            "metrics":["R","G","B","Y","C","RminusB","meanRBminusG"],"byInitialY":out}

def panel_dots(key, areas):
    """Count non-dark pixels under each icon. Never infer a hidden setting."""
    image=load(key)
    out=[]
    for label,x,y in areas:
        rect=[x-7,y-5,x+8,y+6]
        a=image[y-5:y+6,x-7:x+8]
        out.append({"label":label,"rect":rect,"count":int((a.max(axis=2)>84).sum()),
                    "minRGB":a.min(axis=(0,1)).tolist(),"maxRGB":a.max(axis=(0,1)).tolist()})
    return out

def gradient_match(scene, boxes):
    """Search 81 integer offsets for agreement in native horizontal/vertical differences."""
    stages=SCENES[scene][0]
    a=load(stages[0][0])@Y
    def diff(x,y,X,Yend):
        g=a[y:Yend,x:X]
        return np.stack((g[1:-1,2:]-g[1:-1,:-2],g[2:,1:-1]-g[:-2,1:-1]))
    out=[]
    for box in boxes:
        ranks=[]
        links=[(j,j+1) for j in range(len(stages)-1)]+[(0,j) for j in range(2,len(stages))]
        for j,k in links:
            ref=diff(*locate(box,stages[j][1]))
            x,y,X,t=locate(box,stages[k][1])
            scores=[]
            for dx in range(-4,5):
                for dy in range(-4,5):
                    target=diff(x+dx,y+dy,X+dx,t+dy)
                    d=(np.sum(ref*ref)*np.sum(target*target))**.5
                    if d:
                        scores.append((round(float(np.sum(ref*target)/d),6),dx,dy))
            ranks.append({"from":j,"to":k,"bestTwo":sorted(scores,reverse=True)[:2]})
        out.append({"rect":box,"ranks":ranks})
    return out

def verify(data):
    for key,v in data.items():
        stages,regions,marks,jitter,texture=SCENES[key]
        assert v["stages"]==json.loads(json.dumps(stages))
        assert v["jitter"]==jitter and set(v["regions"])==set(regions)
        assert len(v["landmarks"])==len(stages)-1
        for group in v["landmarks"]:
            assert len(group)==len(marks)
            for hit,pair in zip(group,marks):
                assert hit[:2]==list(pair) and all(-4<=n<=4 for n in hit[5:])
        for k,z in v["regions"].items():
            assert len(z["states"])==len(stages) and len(z["legs"])==len(stages)-1
            for row,(source,mapping,_) in zip(z["states"],stages):
                shape=SOURCES["images"][source]
                x,y,X,t=row["rect"]
                assert row["rect"]==locate(regions[k],mapping)
                assert 0<=x<X<=shape["width"] and 0<=y<t<=shape["height"]
                assert row["n"]==(X-x)*(t-y) and len(row["value"])==len(v["metrics"])
                r,g,b,yy,c,rb,light,mag=row["value"][:8]
                assert abs(np.dot([r,g,b],Y)-yy)<.0002 and abs(r-b-rb)<.0002
                assert abs((r+b)/2-g-mag)<.0002 and 0<=light<=100 and 0<=c<=255
            for p,q,step in zip(z["states"],z["states"][1:],z["legs"]):
                assert np.max(np.abs(np.array(q["value"])-p["value"]-step["delta"]))<.0002
                assert all(a<=b<=c for a,b,c in zip(step["lo"],step["delta"],step["hi"]))
    if "denim" in data:
        d=data["denim"]["check"]
        assert sum(x["n"] for x in d["byInitialY"].values())==66000
        assert [[x["Warmth"][0],x["Tint"][0]] for x in d["dots"]]==[[0,0],[4,0],[4,4]]
    if "fabric" in data:
        assert data["fabric"]["dots"][-2]["count"]==0
    if "bed" in data:
        assert data["bed"]["dots"][2]["count"]>0

if __name__=="__main__":
    ap=argparse.ArgumentParser()
    group=ap.add_mutually_exclusive_group()
    group.add_argument("--online","--fetch",action="store_true")
    group.add_argument("--input","--folder",type=Path)
    ap.add_argument("--check",action="store_true")
    ap.add_argument("--scene",choices=tuple(SCENES))
    ARGS=ap.parse_args()
    if ARGS.input is None and not ARGS.online:
        expected=json.loads((ROOT/"measured.json").read_text())
        if set(expected)!=set(SCENES):
            raise ValueError("Scene index changed")
        verify(expected)
        print("Checked stored tables only. Use --folder DIR or --fetch to remeasure.")
        raise SystemExit
    results={key:compare(*v) for key,v in SCENES.items() if ARGS.scene in [None,key]}
    if "denim" in results:
        results["denim"]["check"]=denim_check()
    if "fabric" in results:
        results["fabric"]["dots"]=panel_dots("DCT12",[
            ("色温",239,370),("锐化",122,802),("清晰度",239,802),
            ("锐化",122,1230),("清晰度",239,1230)])
    if "bed" in results:
        results["bed"]["dots"]=panel_dots("DCT10",[
            ("色温",119,195),("锐化",61,404),("锐化",61,617),("清晰度",119,617),
            ("对比度",157,831),("对比度",141,1045),("打亮",199,1045),
            ("亮度",99,1259),("对比度",157,1259),("打亮",215,1259)])
    for scene,boxes in {
        "denim":[[5,5,267,253]],"fabric":[[58,10,651,43],[52,104,91,121]],
        "bed":[[27,10,322,23],[28,55,328,63],[137,10,322,23]]
    }.items():
        if scene in results:
            results[scene]["alignment"]=gradient_match(scene,boxes)
    results=json.loads(json.dumps(results))
    verify(results)
    if ARGS.check:
        expected=json.loads((ROOT/"measured.json").read_text())
        for key,scene in results.items():
            if expected[key]!=scene:
                raise ValueError(key+" measurement changed")
        print(f"Reproduced {len(results)} scene(s)")
    else:
        print(json.dumps(results,ensure_ascii=False,indent=1))
