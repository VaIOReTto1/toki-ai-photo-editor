"""Report reference distances only after the blind result files have been locked."""
import re
from statistics import median
from collections import Counter
from cards import STAMP,RM
from diagnose import collect,ROOT,lines,keyed,preview,zones,md,LABEL,GROUPS

def verify(rows):
    refs=keyed([r for i in range(1,51) for r in lines(f'reference/{i:02d}')])
    assert set(refs)=={q['id'] for q in rows} and len(rows)==900
    for q in rows:
        r=refs[q['id']]
        assert r['source']==q['pixels'] and r['grid']==q['grid']
        assert r['status'] in RM
        if r['status']=='missing':
            assert 'reference' not in r and 'areas' not in r
            continue
        for k in ['pixels','reference']:assert re.fullmatch('[a-f0-9]{64}',r[k])
        want='same-pixels' if r['source']==r['pixels'] else 'same-grid' if r['grid']==r['reference'] else r['align']['status']
        assert want==r['status']
        if want!='pass':
            assert 'mae' not in r and 'areas' not in r
            continue
        d=r['align']
        assert d['index']==0 and min(d['rms'])>=4
        assert d['corr']>=.86 and d['corr']-d['alt']>=.0389
        assert d['zero']>=.58 and d['zero']-d['best']>=-.0161
        assert (r['w'],r['h'])==(q['a']['width'],q['a']['height'])
        assert r['all']['n']==r['w']*r['h'] and r['all']['change']>0
        assert len(r['areas'])==3 and all(len(t)==8 for t in r['areas'])
        assert set(r['mae'])==set(q['delta'])
        assert all(len(e)==4 and all(0<=v<=510 for v in e) for e in r['mae'].values())
        assert abs(r['mae']['O'][0]-r['all']['abs'])<=.001
        if q['control']:
            alt=r['control']
            assert set(alt['mae'])==set('OMN') and alt['mae']['O']==r['mae']['O']
            assert len(alt['areas'])==3 and all(len(t)==8 for t in alt['areas'])
            assert all(len(e)==4 and all(0<=v<=510 for v in e) for e in alt['mae'].values())
            q['control']['ref']=alt
        else:assert 'control' not in r
        q['ref']=r
    return refs

def metric(chosen,fields):
    valid=[v for v in fields if v is not None]
    if not valid:return '—'
    z=median(valid)
    return f'{z:.2f}' if chosen=='O' else f'{z:+.2f}'.replace('-0.00','0.00').replace('+0.00','0.00')

def actual(q,k):
    return q[k] if k in ['Q','S'] else k

def gap(q,key,j):
    if key in ('U','B'):return gap(q['control'],'S' if key=='U' else 'Q',j)
    values=q['ref']['mae']
    a=values[actual(q,key)][j]
    return a if key=='O' else a-values['O'][j]

def boxdiff(q,key,role,axis):
    if key in ('U','B'):return boxdiff(q['control'],'S' if key=='U' else 'Q',role,axis)
    ref=q['ref']['areas'][role][axis]
    src=q['ev']['source'][role][axis]
    dest=preview(q['ev'],actual(q,key))['areas'][role][axis]
    if None in [ref,src,dest]:return None
    return abs(dest-ref)-(0 if key=='O' else abs(src-ref))

def report(rows,refs):
    ok=[q for q in rows if 'ref' in q]
    doc=['# 盲评结束后，再与参考比较','',
       f"900 张中 {len(ok)} 张通过[同帧检查](alignment.md)，其余 {900-len(ok)} 张只保留原来的盲评，下面的差距表排除这些题。计数指题目，不计为新采集的案例。PPR10K 与 FiveK 取各自专家 C，S24 是风格 0，不与另两组混算。",'']
    labels=[s for s in RM if any(r['status']==s for r in refs.values())]
    data=[]
    for g in GROUPS:
        bucket=[refs[q['id']] for q in rows if q['group']==g]
        c=Counter(q['status'] for q in bucket)
        data.append([STAMP[g],len(bucket),*[c[k] for k in labels]])
    doc+=md(['来源','总数',*(RM[k] for k in labels)],data)
    doc+=['下表 O 行给出原片距参考的误差，其余行均为每张图相对原片的误差变化，再取中位数。负值更近，正值更远。绝对误差先逐像素计算。色彩跨度为同一像素最大与最小通道之差，不能当作饱和度滑杆。第一稿 M、另一稿 N、作者初选 S、复选结果 Q 均在打开参考前锁定。旧 P 是上轮同一输入的初选。','',
       '接近参考和赢得盲评是两件事。只保留一个专家版本会丢掉其他可行的审美方向。数值很接近时不据此断言优劣。','']
    for wave in ('new','paired','reserve'):
        doc+=['## '+LABEL[wave],'']
        body=[]
        for g in GROUPS:
            s=[q for q in ok if q['wave']==wave and q['group']==g]
            for k in {'paired':'OPMNSQ','new':'OMNSQ','reserve':'OMNSQUB'}[wave]:
                d=[gap(q,k,0) for q in s]
                closer='—' if k=='O' else sum(x<0 for x in d)
                farther='—' if k=='O' else sum(x>0 for x in d)
                m=[metric(k,[gap(q,k,j) for q in s]) for j in range(4)]
                local=[metric(k,[boxdiff(q,k,i,c) for q in s]) for i,c in [(0,0),(2,0),(2,1),(2,3)]]
                body.append([LABEL[g],k,len(s),*m,*local,closer,farther])
        doc+=md(['类型','稿','张','亮度','红蓝差','绿偏移','色彩跨度','目标亮度','保护亮度','保护明暗距','保护色彩跨度','亮度更近','亮度更远'],body)
    doc+=['后三个保护量与目标亮度按作者锁定的框先求区域统计，再对照参考，均基于同一作者标出的原片坐标。留出 U、B 是原流程的初选、复选，窗口项按对应组自己的原片框计算变化，和修订组框并不相同，不能直接相减。保护明暗距缺少有效分组时跳过该项。更近和更远按全图亮度误差比较，相等的一并留在总数中。','',
       '## 当盲评和参考指向不同的选择','',
       '仅统计两名验收者明确一致、且参考通过核对的题。先算复选稿和对照稿各自距参考的全图亮度绝对误差。赢家误差更大计为方向不同。编号按题序取前五个，方便回查原因。','']
    table=[]
    for wave,k in [('new','new-QO'),('paired','paired-QP'),('reserve','reserve-QB')]:
        for g in GROUPS:
            s=[q for q in ok if q['wave']==wave and q['group']==g and q['results'][k] in ('W','L')]
            diff=[];equal=0
            for q in s:
                left,right=q['tests'][k]['pair']
                a,b=[q['control']['ref']['mae'][q['control']['Q']][0] if z=='B' else q['ref']['mae'][actual(q,z)][0] for z in [left,right]]
                if a==b:equal+=1
                elif (a<b)!=(q['results'][k]=='W'):diff.append(q)
            nearby='、'.join(f"[{q['id']}](cases/{int(q['cell']):02d}.md#{q['id'].lower()})" for q in diff[:5])
            table.append([k,LABEL[g],len(s),len(s)-len(diff)-equal,equal,len(diff),nearby or '—'])
    doc+=md(['题组','来源','明确胜负','更近','相等','更远','方向不同的例子'],table)
    return '\n'.join(doc).rstrip()+'\n'

def build(record=False):
    rows=collect()+collect(True)
    refs=verify(rows)
    text=report(rows,refs)
    p=ROOT/'reference.md'
    if record and not p.exists():
        with p.open('x',encoding='utf-8') as f:f.write(text)
    assert p.read_text(encoding='utf-8')==text
    print('Reference exclusions and distances confirmed',Counter(q['status'] for q in refs.values()))
if __name__=='__main__':
    import sys
    assert sys.argv[1:] in [[],['--record']]
    build('--record' in sys.argv)
