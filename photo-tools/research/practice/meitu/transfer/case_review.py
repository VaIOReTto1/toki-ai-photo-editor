"""Post-outcome visual notes and a single numerical check per selected parameter block.
All use frozen controls, positions and votes. No new samples or preference estimates.
"""
from collections import Counter
import json
import hashlib
import math
import re
import sys

from results import ROOT, records, write, keyed
from writeup import allrows, link, own_notes
from cards import FIELDS, paragraph, safe, fmt
from diagnose import md, LABEL

FILES = {'review': '86a7517c1d78e4b8028307028656bb82222fcd5ea566addb2b6ca6f3e75f50e7',
         'probe': 'e3503903b66a9458d804313bb51959a2ce931b29eda359996abc9ece0d2f53d4',
         'small-step': 'e6ffcd4ced096da306c3b6832d1f2112f6af9b663afa34bf4dfda1660163bb7e'}
STEPS = {'留':'暂留这一项','退':'先试回退','查':'对照开关','原':'复选留原片'}
STATUS = {'W':'修订胜','L':'旧稿胜','T':'均平','same':'同图','split':'分歧'}
LEVELS = ['mild','base','strong']

def checked_file(name):
    content = (ROOT/(name+'.jsonl')).read_bytes()
    assert hashlib.sha256(content).hexdigest()==FILES[name], name
    return records(name)

def verify_notes(rows, notes):
    assert len(rows)==len(notes)==300
    assert len({r['note'] for r in notes})==300
    for j,(q,r) in enumerate(zip(rows,notes),1):
        assert set(r)=={'id','step','field','value','note'}
        assert q['id']==r['id']==f'X{j:03d}'
        assert r['step'] in STEPS
        assert re.fullmatch('[一-鿿。、，]{29,169}。', r['note'])
        key=q['Q']
        field,value=r['field'],r['value']
        assert (key=='O')==(r['step']=='原')
        if key=='O':
            assert field is None and value is None
        else:
            assert field in FIELDS and type(value) is int and 0<abs(value)<=100
            assert q['params'][key].get(field)==value
            assert f'{field} {value:+d}' in paragraph(q,key).splitlines()
    assert sum(n['step']=='原' for n in notes)==14

def pixels(q, i):
    x1,y1,x2,y2=q['a']['boxes'][i]
    w,h=q['a']['width'],q['a']['height']
    return (math.floor(x1/100*w),math.floor(y1/100*h),math.ceil(x2/100*w),math.ceil(y2/100*h))

def overlap(q):
    a,b=pixels(q,0),pixels(q,2)
    return all(max(a[i],b[i])<min(a[i+2],b[i+2]) for i in (0,1))

def verify_probe(q,r,probe):
    key=q['Q']
    assert key in ['M','N']
    assert set(probe)=={'id','key','field','value',*LEVELS}
    assert q['id']==r['id']==probe['id'] and probe['key']==key
    assert probe['field']==r['field'] and type(probe['value']) is int and probe['value']==r['value']
    ev=q['ev']
    groups=[g for g in q['log'][key]['logs'] if r['field'] in g['settings']]
    assert len(groups)==1 and groups[0]['settings'][r['field']]==r['value']
    if len(groups[0]['settings'])==1:
        assert groups[0]['offAreas']==probe['base']['areas']
        assert groups[0]['without']==probe['base']['without']
    for level in LEVELS:
        block=probe[level]
        assert set(block)=={'without','shifts','areas','whole'} and re.fullmatch('[0-9a-f]{64}',block['without'])
        assert len(block['areas'])==len(block['shifts'])==len(ev['n'])==3
        full=ev[key][level]
        changed,amount,peak,three=block['whole']
        assert all(type(n) is int for n in block['whole'])
        assert 0<=three<=changed<=full['all']['n']==q['a']['width']*q['a']['height']
        assert 0<=peak<=min(255,amount) and (three>0)==(peak>=3)
        assert (changed==0)==(block['without']==full['pixels'])
        assert changed+2*three<=amount<=peak*three+min(2,peak)*(changed-three)
        for i,n in enumerate(ev['n']):
            l,t,u,v=pixels(q,i)
            assert n==(u-l)*(v-t)>0
            a=block['areas'][i]
            b=ev[key][level]['areas'][i]
            moved,total=block['shifts'][i]
            assert type(moved) is type(total) is int and 0<=moved<=n and moved<=total<=moved*255
            assert moved<=changed and total<=min(amount,peak*moved)
            assert len(a)==len(b)==8
            for k,(c,d) in enumerate(zip(a,b)):
                if d is None:
                    assert k==1 and c is None
                    continue
                assert type(c) in (int,float) and math.isfinite(c) and abs(c)<= (n if k>=6 else 255)
                if k>=6:
                    assert type(c) is int and 0<=c<=n and abs(c-d)<=moved
                if k in (0,2,3,4):
                    assert abs(c-d) <= (1 if k==0 else 2)*total/n+.00101
            if block['without']==ev[key][level]['pixels']:
                assert moved==0
            if not moved:
                assert a==b

def readout(q,probe,level):
    off=probe[level]
    base=q['ev'][q['Q']][level]
    def diff(i,j):
        v,w=off['areas'][i][j],base['areas'][i][j]
        return fmt(v-w) if v is not None and w is not None else '—'
    def move(i):
        return f"{off['shifts'][i][1]/q['ev']['n'][i]:.1f}"
    return [diff(0,0),diff(0,1),diff(2,0),move(0),move(2)]

# Written after the probes. Keep the original guesses visible alongside corrections.
LIMITS = {
    'X050':'右边的物体只能确认是紫红色块。基准模拟只动了一个像素，不能用这一项解释右侧颜色或唇色的变化。',
    'X059':'从彩格颜色推断应加绿，证据不足。三档最大变化都只有一级，先看格口和内侧的明暗。',
    'X136':'修正初看。枝叶更好读不能归给绿色明度。先核对整体明暗组，不把提绿当成裙摆清楚的必要条件。',
    'X140':'黄绿车身未必主要落在绿色范围。三档最大变化都只有一级，不能说是此项改变了车漆。',
    'X205':'两人侧脸上的蓝光在原片已有。阴影蓝虽只移动一两级，波及范围却大，保留与否还需看整片暖光的平衡。',
    'X220':'基准模拟仅有少数像素改变一级。不能指望用紫色代替无法读取的粉色或洋红色来控制整个座垫。',
    'X288':'修正初看。暮色里草地变亮的主要线索在明暗组，不能归给绿色明度。重点复看深色长条两侧的过渡。',
    'X290':'修正初看。撤掉绿色明度变化极小。先看明暗组是否抬浅叶间暗处，不靠单撤这项找回层次。'
}
# Same diagnostic trigger, different subject and stop condition on each frame.
# These suggestions follow the readouts. They have not gone through a new vote.
RETURN = {
    'X009':('曝光','撤掉曝光，雨珠和椅背所在处的明暗距也会缩小。先盯前沿那道白弧，若它和雨珠一起黯下去，宁可留住左下的亮方块。'),
    'X017':('曝光','减曝光也会削弱笑脸和握勺处的明暗。先比较少抬暗部，左侧小脸的眼窝与鼻尖若又糊在一起，就留住那点窗光。'),
    'X028':('曝光','少加暗部能让小径这边的明暗拉开，对天空前的枝杈亮度影响更小。先试这一步，灌丛若吞掉树身的下缘就停。'),
    'X033':('光感','撤光感对侧脸的明暗距影响很小。少提暗部可供对看，尤其看金色薄纱能否从长发里分出来。两处取样有重叠。'),
    'X034':('暗部','小退暗部后，轮子所在处的层次变化随模拟强弱改变。先辨轮缘和驾驶室，若黑车只剩一整块，就不要再压。'),
    'X068':('曝光','撤掉曝光，花丛和白树干所在处都会明显变暗。若白树干的分叉先不见了，先退回去看花与草的颜色能否分开。'),
    'X089':('曝光','少加曝光同时削弱把手处的明暗。试着少抬暗部，比较把手能否从门板上凸出来。不要为压住大片倒影而牺牲点点碎光。'),
    'X092':('曝光','小退曝光时正面和右塔窗列的明暗距都缩小。少抬暗部在基准模拟里能拉开正面层次。看左墙还像受着斜阳时就停。'),
    'X106':('曝光','少给亮度和少给曝光都会收窄树冠这边的明暗距。若为了压低云层反使树干和远树相连，保留原片更合适。'),
    'X122':('曝光','少抬暗部对蓝手套的层次有利，右侧紫手套的间距却在缩小。若紫手指连成一片，宁可留上排绒球亮一点。'),
    'X138':('曝光','整项退掉，白烛和墙所在处的明暗距损失很大。小退亮度也有代价。先数能看见多少个火点，台布再亮也别把烛光压没。'),
    'X187':('曝光','少抬暗部可以让雪峰和前山的明暗更分明，右侧两层山的间距也变大。若山脊间的薄蓝沉成一片黑，就恢复一点。'),
    'X195':('曝光','少给曝光会一起削弱脸侧和卷发所在处的层次。少提暗部对侧脸影响较小，卷发仍有代价。发梢一贴住墙影就退回。'),
    'X231':('暗部','修正初看。别一次大幅退暗部，轻退时石像的间距变化很小，远处尖塔一带反而能拉开。以下巴的凹凸还在为限。'),
    'X239':('暗部','少提暗部能降低入口的亮度，对左下云片几乎没有影响。别寄望靠它找回天空。门洞和玻璃又连起来就退回。'),
    'X247':('曝光','撤曝光会让叶丛和右上石缝一起变暗，两处的降幅很接近。若叶缘仍和石面混在一起，就先分辨灰绿与石灰的色差。'),
    'X264':('亮度','少加亮度或曝光都可能削弱花朵所在处的层次。先试少提暗部，沿花筒看浅紫灰与白边，花苞细茎消失前停。'),
    'X287':('亮度','小退亮度对小镇的明暗距影响很小，方向也不稳定。少提暗部可供对照，先看红瓦能否从浅墙分开，兼顾坡下的小树。'),
    'X293':('曝光','撤曝光会收窄桥架处的明暗距，暗部在这份稿里本来就压过。横梁若变深却和枝条粘住，先恢复一些光看斜撑。'),
    'X295':('曝光','整项撤掉，水纹反差也会损失。先看黄叶旁由浅入深的那道弧线，若外圈还没连上，沙底的深浅已经看不出，就退回。')
}

def caveat(q, r, probe):
    """Post-hoc flags for low response and for losses of spacing after complete removal."""
    if probe is None:return ''
    i=q['id']
    small=max(probe[p]['whole'][2] for p in LEVELS)<3
    assert small==(i in LIMITS)
    if small:return LIMITS[i]
    if i=='X148':
        return '修正初看。只减五格亮度会缩小目标明暗距。若在意镜框下的转折，先比较同幅度回调暗部，差异很小。'
    if i=='X176':
        return '小幅降低曝光与暗部都会缩小目标明暗距。要检查眼神，一旦更难辨认就回到原先的光线。'
    if i=='X185':
        return '修正初看。完全撤曝光会明显削弱目标内的层次。小退暗部的方向也随模拟强弱改变，先看帽檐和白包细带。'
    if r['step']=='退' and r['field'] in ('亮度','曝光','光感','暗部') and r['value']>0:
        delta=readout(q,probe,'base')
        if delta[1]!='—' and float(delta[1])<0:
            field,remark=RETURN[i]
            assert field==r['field']
            return remark
    return ''

def checked(rows, notes=None, probes=None):
    if notes is None:notes=checked_file('review')
    if probes is None:probes=checked_file('probe')
    verify_notes(rows,notes)
    assert [p['id'] for p in probes]==[q['id'] for q in rows if q['Q']!='O']
    lookup=keyed(probes)
    out={}
    for q,r in zip(rows,notes):
        i=q['id']
        title=STEPS[r['step']]
        readings=[]
        if i in lookup:
            verify_probe(q,r,lookup[i])
            title+=f" · {r['field']} {r['value']:+d}"
            readings=[readout(q,lookup[i],p) for p in LEVELS]
        out[i]=dict(step=r['step'],title=title,note=r['note'],readings=readings,
                    caution=caveat(q,r,lookup.get(i)),
                    overlap=overlap(q) if readings else None,
                    whole=[lookup[i][p]['whole'] for p in LEVELS] if readings else [],
                    pixels=q['ev']['M']['base']['all']['n'] if readings else None)
    assert all(out[i]['caution']==message for i,(_,message) in RETURN.items())
    return out

def caveats(post):
    return {i:r['caution'] for i,r in post.items() if r['caution']}

def report(rows,post):
    notes=checked_file('review')
    probes=checked_file('probe')
    table=keyed(rows)
    assert set(post)==set(table) and len(own_notes(rows))==6
    counts=Counter(r['step'] for r in notes)
    assert counts=={'退':78,'留':60,'查':148,'原':14}
    labels=[]
    for step,title in STEPS.items():
        freq=Counter(q['results']['x-QP'] for q in rows if post[q['id']]['step']==step)
        assert sum(freq.values())==counts[step]
        labels.append([title,counts[step],*[freq[f] for f in STATUS]])
    nonoverlap=[p for p in probes if not post[p['id']]['overlap']]
    def more(p,level):
        n=table[p['id']]['ev']['n']
        z=p[level]['shifts']
        return z[0][1]*n[2]<z[2][1]*n[0]
    amounts=[sum(more(p,profile) for p in nonoverlap) for profile in LEVELS]
    assert amounts==[58,55,54] and len(nonoverlap)==149
    unclear=[]
    for p in probes:
        i=p['id']
        if i not in LIMITS:continue
        r=post[i]
        z=table[i]
        log=next(t for t in z['log'][z['Q']]['logs'] if t['group']=='light')
        drop=log['offAreas'][0][0]-z['ev'][z['Q']]['base']['areas'][0][0]
        unclear.append([link(z),p['field']+f" {p['value']:+d}",f"{p['base']['whole'][0]:,} / {r['pixels']:,}",
                        '、'.join(str(h[2]) for h in r['whole']),fmt(drop),r['caution']])
    assert len(unclear)==8
    active=keyed(probes)
    plans=[]
    for k in ('曝光','暗部','亮度','HSL-明度-橙色','高光'):
        ids=[r['id'] for r in notes if r['step']=='退' and r['field']==k]
        signs=Counter()
        for i in ids:
            q=table[i]
            start=q['ev'][q['Q']]['base']['areas'][0][1]
            end=active[i]['base']['areas'][0][1]
            signs['缺' if start is None or end is None else '增' if end>start else '减' if end<start else '平']+=1
        plans.append([k,len(ids),*[signs[k]for k in '增平减缺']])
    assert plans[0]==['曝光',20,5,0,15,0] and plans[1]==['暗部',18,14,0,4,0]
    intro=['# 逐张复看与单项核对','',
       '[原先的盲测结果](README.md) · [300 张留档](index.md) · [小步回调](small-step.md) · [离线查阅页](../meitu-book.html) · [重算方法](reproduce.md)','',
       '**先看照片，再检查自己归因是否站得住。** 主报告和预定的六个案例完成后，另把 300 张的原片、修订复选、上轮全局初选逐张并排复看。此时已知选票。对每张留用的参数只标一项优先核对，先写下[初看意见](review.jsonl)，再用同一原片[单独归零](probe.jsonl)，保留其他数值。14 张复选留原，未套用落选稿。没有补票、改稿、增加样本或重做盲评。','',
       '## 初看有多少地方需要再想','',
       *md(['初看动作','张数',*STATUS.values()],labels),
       '“暂留”指这一项值得先保留，例如 X110 虽然整稿输给旧稿，花瓣仍需要透光。“回退”只建议比较减量。“对照开关”先查作用方向。“留原片”记录当时的选择，也可能不如旧稿。以上意见不是独立评分。','',
       '**回退时别把层次一并拿走。** 在建议先试回退曝光的 20 张里，全部撤掉后有 15 张目标内明暗距反而缩小。建议先试收回暗部的 18 张里，撤掉后 14 张扩大、4 张缩小。只列建议回退次数最多的五项，按基准响应计算。每行面对的照片不同，不能推断某一项更好。','',
       *md(['初看想先退的项目','张','明暗距增加','不变','缩小','不可比'],plans),
       '- [X148](cases/13.md#x148) 初看想先撤亮度。基准模拟完全撤回后目标和保护区平均亮度分别低了 6.6、6.5，目标明暗距也缩小 2.1。再看[同幅度的小步回调](small-step.md)，若先保镜框下的转折，可以改为少提一点暗部。[X176](cases/15.md#x176) 却是反例，两个动作都可能损失脸部层次。',
       '- [X226](cases/19.md#x226) 和 [X235](cases/20.md#x235) 都压了很多高光。前者撤回后，面部所在框平均亮度增加 13.0，保护区只增加 0.9。后者人物与白岩所在框增加 7.2，远山保护区却增加 12.7。保不保留要看光落在什么地方。',
       '- [X186](cases/16.md#x186) 的故事靠两人鼻尖之间的晚霞和两条剪影讲清楚。[X262](cases/22.md#x262) 要读回头的目光。同是黄昏人像，前一张不必看清眼睛，后一张则要先看是否能认出眼神。','',
       '## 单项归零，整张都很少变化的八例','',
       '这里列出三档模拟下，整张图任何一个像素的任一 RGB 通道变化都不到 3 级的全部案例。这是检查细微变化的描述性分组，未做视觉阈值测试。计数为基准模拟有变化的像素数与总像素数。最大变化按较弱、基准、较强排列。为便于对照，还列出原先整组明暗归零后目标亮度变化。两种归零各从完整稿重算，不可相加。','',
       *md(['编号','初看选项','改变像素','三档最大变化','撤明暗组','核对与修正'],unclear),
       '例如 X050，基准档在三个原定框里都没有变化，整张也只有一个像素变化一级。X205 则有相当多的像素移动一两级。不能把两种情况都叫作完全没有影响。X136、X288 虽然整稿胜出，本地模拟并不支持把画面变清楚的功劳归给绿色明度。','',
       '## 怎么读下面的表','',
       '编号点进原始构思、双稿理由、换位评语、分组步骤和当时留用的唯一参数。控件旁是原复选值。后两列是单项归零后减完整稿，分别列目标亮度、保护亮度和目标明暗距，采用基准模拟。正数表示归零后更亮或间距更大。目标明暗距用原片固定的浅色、深色两组像素的平均亮度差。0.0 可以是舍入结果，破折号为无读数。','',
       '模拟器的色彩调整通常维持平均亮度。离线页另列每像素 RGB 三个通道中最大绝对变化的区域均值。286 张有参数的案例里，149 张的目标框和保护框在像素上不重叠。保护框均值更大的张数在较弱、基准、较强三档分别为 58、55、54。其他 137 张仍列数值并在查阅页注明重叠。框内可能有周围物体，保护也不要求纹丝不动。','',
       '复看的是公开授权缩图。数值采用 8 位编码，不代表美图实机、成片五审、专家审美或手机用户偏好。每项回调只用来检查建议，不能分次粘贴。','']
    for start in (0,100,200):
        bodies=[]
        for q in rows[start:start+100]:
            i=q['id']
            r=post[i]
            desc=safe(r['note'])
            if r['caution']:desc+=' **核对后**　'+safe(r['caution'])
            vals=r['readings'][1] if r['readings'] else ['—']*5
            bodies.append([link(q),LABEL[q['group']],STATUS[q['results']['x-QP']],r['title'],desc,
                           f'{vals[0]} / {vals[2]}',vals[1]])
        intro+=['### X%03d 至 X%03d'%(start+1,start+100),'',
                *md(['编号','组','原对照','事后初看','可见取舍与核对','目标 / 保护亮度','目标间距'],bodies)]
    return '\n'.join(intro)

def publish(rows,post,record=False):
    write('review.md',report(rows,post),record)
    write('cautions.json',json.dumps(caveats(post),ensure_ascii=False,indent=2)+'\n',record)

if __name__=='__main__':
    assert sys.argv[1:] in [[],['--record']]
    rows=allrows()
    post=checked(rows)
    publish(rows,post,'--record' in sys.argv)
    print('Checked',len(post),'post-outcome notes,',len(caveats(post)),'qualifications,',
          sum(bool(x['readings']) for x in post.values()),'individual settings')
