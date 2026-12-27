"""Post-commit diagnostics. No preferences or settings can be changed by these measurements."""
from collections import Counter,defaultdict
from itertools import combinations
from statistics import median
from math import isclose, isfinite
from pathlib import Path
import json,sys
from results import compute,records,write,md,LABEL,GROUPS,ROOT,keyed
from verify import save_or_check
from frame import verify

REF_NAMES={'portrait':'PPR10K C 人像参考','mobile':'S24 设备风格 0','scene':'FiveK 专家 C'}
STATUS={'pass':'通过','size':'尺寸','orientation':'方向','edge':'边缘','shift':'平移','weak':'弱纹理',
        'layout':'构图','same-grid':'相同网格','same-pixels':'相同像素','missing':'无参考'}
METRICS=['亮度','红蓝差','绿偏差','通道差','暗面亮度','亮面亮度']
METHODS={'O':'原片','D0':'同名取整','D1':'只换曝光','D2':'加调对比与饱和','Q':'新稿','B':'旧稿'}
NAMES=('目标','参照','保护')
def group(key):
    return [t for i in range(1,26) for t in records(key+f'/{i:02d}')]
def read_arm(control):
    path='control/' if control else ''
    authors=keyed(group(path+'authors'));measures=keyed(group(path+'measure'))
    selected=keyed(records('decisions/'+('e'if control else 'd')))
    logs=group(path+'steps')
    steps={(t['id'],t['key']):t for t in logs}
    assert len(authors)==len(measures)==len(selected)==300
    assert len(steps)==len(logs)==600
    return {i:(a,measures[i],selected[i],{key:steps[i,key]for key in 'MN'}) for i,a in authors.items()}

def union_rows():
    sample=verify()
    new,old=read_arm(False),read_arm(True)
    reference=keyed(group('reference'))
    assert len(reference)==300
    seen=set()
    for q in sample:
        i=q['id'];ref=reference[i]
        assert ref['source']==q['pixels'] and ref['status'] in STATUS
        assert ref['reference']['grid']==q['grid']
        assert ('moves'in ref)==(q['group']=='scene')
        if ref['status']!='pass':
            assert 'errors' not in ref
        else:
            p=ref['reference']
            assert p['align']['status']==p['status']=='pass'
            assert p['align']['index']==0
            pair=(q['grid'],p['reference'])
            assert pair not in seen and pair[0]!=pair[1] and p['pixels']!=q['pixels']
            seen.add(pair)
            base=ref['errors']
            assert set(base)==({'O','Q','B','D0','D1','D2'}if q['group']=='scene'else {'O','Q','B'})
            assert ref['truth']['pixels']==p['pixels'] and ref['truth']['mae']==[0]*4
            assert ref['truth']['tails']==[0]*2 and base['O']['delta']['change']==0
            assert base['O']['pixels']==q['pixels']
            for arm,k,n in [(new,'Q','reference'),(old,'B','control')]:
                a,m,c,h=arm[i]
                chosen=c['Q']
                assert c['key']['Q']['pixels']==base[k]['pixels']==a['options'][chosen]['pixels']
                assert ref['selected'][k]==chosen
                assert ref[n]['mae'][chosen]==base[k]['mae']
                if chosen!='O':assert m[chosen]['base']['all']==base[k]['delta']
            for t in [*base.values(),ref['truth']]:
                assert len(t['mae'])==4 and len(t['tails'])==2
                assert all(isfinite(v)and 0<=v<=510 for v in t['mae']+t['tails'])
                lo,hi,black,white=t['events']
                assert 0<=black<=lo<=t['delta']['n'] and 0<=white<=hi<=t['delta']['n']
        yield dict(q=q,new=new[i],old=old[i],ref=ref)

def area(r):
    x,y,u,v=r
    return (u-x)*(v-y)
def overlap(a,b):
    shared=max(0,min(a[2],b[2])-max(a[0],b[0]))*max(0,min(a[3],b[3])-max(a[1],b[1]))
    return shared/min(area(a),area(b))
def zone(item):
    if item['ref']['status']!='pass':return None
    options=[]
    def levels(t):return [a[0]for a in t]
    for which,(arm,refkey)in enumerate([('new','reference'),('old','control')]):
        a,m,c,h=item[arm]
        target=levels(item['ref'][refkey]['areas'])
        orig=levels(m['source'])
        delta=[round(u-v,3)for u,v in zip(target,orig)]
        for i,j in combinations(range(3),2):
            rects=[a['boxes'][t]for t in (i,j)]
            shared=overlap(*rects)
            if shared>.1 or min(delta[i],delta[j])>-8 or max(delta[i],delta[j])<8:continue
            s=min(abs(delta[i]),abs(delta[j]))
            near=abs(round(orig[i]-orig[j],3))<=12
            def pick(k):return [k[i],k[j]]
            label='新' if which==0 else '旧'
            options.append(((not near,-s,which,i,j),dict(id=item['q']['id'],arm=arm,owner=label,region=[i,j],
                  boxes=rects,overlap=round(shared,5),source=pick(orig),reference=pick(target),
                  near=near,strength=s,difference=pick(delta))))
    if not options:return None
    r=min(options,key=lambda p:p[0])[1]
    locations=item['ref']['regions'][r['arm']]
    r['values']={k:[z[idx][0]for idx in r['region']]for k,z in locations.items()}
    assert r['values']['O']==r['source']
    r['error']={k:round(sum(abs(x-y) for x,y in zip(v,r['reference']))/2,3)for k,v in r['values'].items()}
    r['both']={k:all(abs(x-y)<abs(t-y) for x,y,t in zip(v,r['reference'],r['source']))for k,v in r['values'].items()}
    return r

def rate(a,b):
    return f'{100*a/b:.1f}%' if b else '—'
def middle(q):
    return round(median(q),3)if q else None
def splitpick(figures):
    byid=sorted(figures,key=lambda r:(-r['strength'],r['id']))
    return next((r['id']for r in byid if r['near']),None)
def regions(data):
    wins={}
    for t in data:
        r=zone(t)
        if r:wins[r['id']]={**r,'group':t['q']['group']}
    selected={g:splitpick([r for r in wins.values()if r['group']==g])for g in GROUPS}
    return {'samples':wins,'additional':selected}
def pretty(v):
    return '—' if v is None else f'{v:.2f}'
def region_table(result,data):
    rows=result['samples']
    allrows=list(rows.values())
    n=sum(q['ref']['status']=='pass' for q in data)
    summary=[]
    for g in ['全部',*GROUPS]:
        z=[q for q in allrows if g=='全部' or q['group']==g]
        for near in [False,True]:
            u=[q for q in z if not near or q['near']]
            summary.append([LABEL.get(g,g),'亮度相近'if near else'全部反向',len(u),
                            *[pretty(middle([q['error'][k]for q in u]))for k in 'OQB'],
                            *[sum(q['both'][k]for q in u)for k in 'QB']])
    labels={**LABEL,'全部':'全部'}
    specific='、'.join(labels[k]+' '+(v or '无')for k,v in result['additional'].items())
    txt=['# 同一画面里，两处要往相反方向走','',
        '[复看规则](review-rules.md) · [同位置记录](regions.json) · [总体误差](reference.md)','',
        f"通过对位的 {n} 张中，{len(rows)} 张能在制稿时选定的框内找到一对相反的亮度变化。其中 {sum(t['near']for t in allrows)} 张两框原均值相差不超过 12 级。框由看原片的作者选定，取哪一对由约定规则和事后参考决定。这是用来排查的信号，不能断言参考使用了局部工具。",'',
        '每张只取一对框，在这两块完全相同的位置，分别比较原片、新稿和旧稿与参考的平均亮度误差。两块各取绝对值，再平均，最后报各照片的中位数。两框都改善一栏要求每一块与参考的距离都比原片小。亮度相近行是上一行的子集。','',
        *md(['来源','范围','张','原误差','新误差','旧误差','新两框都改善','旧两框都改善'],summary),
        f'预定补充复看为{specific}。','',
        '区域内可能混有不同颜色、不同受光面或背景。即便两框均值接近，也可能只需要对比度、光源校正或一个单色明度。先看两处是否能分开，再决定是否有必要局部处理。找不到全局解时就保留已有的好处。','']
    return '\n'.join(txt)

def metrics(item,arm):
    z=item['ref']['errors'][arm]
    return z['mae']+z['tails']
def compare(cases,X,Y):
    notes=[]
    for i in range(6):
        diff=[round(metrics(t,X)[i]-metrics(t,Y)[i],3)for t in cases]
        wins=sum(d<0 for d in diff)
        ties=diff.count(0)
        notes.append([wins,ties,len(diff)-wins-ties,middle(diff)])
    return notes
def dist(row):
    result=[]
    for t in row:
        n=t['ref']['errors']['O']['delta']['n']
        assert t['ref']['truth']['delta']['n']==n
        result.append(n)
    return result
def estimate(cases,k):
    m=[middle([metrics(t,k)[j]for t in cases])for j in range(6)]
    ev=[t['ref']['errors'][k]for t in cases]
    ns=dist(cases)
    events=[middle([v['events'][j]*100/n for n,v in zip(ns,ev)])for j in range(4)]
    drift=[middle([(v['events'][j]-t['ref']['truth']['events'][j])*100/n for t,n,v in zip(cases,ns,ev)])for j in range(4)]
    clip={k:sum(x['delta'][k]>0 for x in ev)for k in ['atTop','atBottom','newFull','newBlack']}
    return dict(median=m,events=events,drift=drift,clip=clip)
def compare_groups(cases,full):
    methods=METHODS if full else {k:METHODS[k]for k in 'OQB'}
    contrast=[('Q','O'),('B','O'),('Q','B')]
    if full:
        contrast.extend([('D0','O'),('D1','O'),('D2','O'),('D1','D0'),('D2','D1'),('D2','D0'),('Q','D2')])
    return dict(n=len(cases),estimates={k:estimate(cases,k)for k in methods},
        pairs={x+'-'+y:dict(identical=sum(t['ref']['errors'][x]['pixels']==t['ref']['errors'][y]['pixels']for t in cases),
                deltas=compare(cases,x,y))for x,y in contrast})

def settings_count(items):
    out={}
    for k in ['Exposure','Brightness','Contrast','Saturation']:
        v=[q['known'][k]for q in items if k in q['known']]
        table={}
        for mode in ['D0','D1','D2']:
            hist=Counter()
            for q in items:
                z=q['hypotheses'][mode]
                for flag in ['zero','beyond','limit']:
                    hist[flag]+=int(k in z[flag])
            table[mode]=dict(hist)
        out[k]=dict(n=len(items),known=len(v),absent=len(items)-len(v),zero=sum(float(x)==0 for x in v),modes=table)
    skipped=Counter(u for q in items for u in q['omitted'])
    return dict(fields=out,skipped=skipped)
def rederive(data):
    groups={};stats={}
    for key in GROUPS:
        z=[q for q in data if q['q']['group']==key]
        groups[key]=Counter(r['ref']['status'] for r in z)
        assert set(groups[key])<=set(STATUS)
        assert len(z)==100
        usable=[q for q in z if q['ref']['status']=='pass']
        stats[key]=compare_groups(usable,key=='scene')
        if key=='scene':
            def exp(r):return float(r['ref']['moves']['known'].get('Exposure','nan'))
            fields=settings_count([r['ref']['moves']for r in z])
            subsets={}
            for name,keep in [('whole',lambda v:v.is_integer()and v!=0),('small',lambda v:abs(v)<=1),
                ('noLimit',lambda v:isfinite(v))]:
                s=[r for r in usable if keep(exp(r))and(name!='noLimit' or not r['ref']['moves']['hypotheses']['D2']['beyond'])]
                subsets[name]=compare_groups(s,True)
    return dict(status=groups,sets=stats,fields=fields,subsets=subsets)

def describe(doc):
    checks=[];levels=[];pairs=[];clips=[]
    for g in GROUPS:
        hist=doc['status'][g]
        checks.append([LABEL[g],sum(hist.values()),hist.get('pass',0),
                       '、'.join(f'{STATUS[z]} {n}'for z,n in hist.items()if z!='pass')or'—'])
        v=doc['sets'][g]
        for k,metrics in v['estimates'].items():
            levels.append([LABEL[g],METHODS[k],v['n'],*[pretty(x)for x in metrics['median']]])
            clips.append([LABEL[g],METHODS[k],*[pretty(x)for x in metrics['events']],
                          *[pretty(x)for x in metrics['drift'][:2]],
                          metrics['clip']['newBlack'],metrics['clip']['newFull']])
        for k,pair in v['pairs'].items():
            x,y=k.split('-');d=pair['deltas']
            pairs.append([LABEL[g],x+' 对 '+y,pair['identical'],*d[0][:3],*[pretty(a[3])for a in d]])
    subgroup=[]
    for s,title in [('whole','曝光为非零整档'),('small','曝光绝对值 ≤ 1'),('noLimit','D2 全部在范围内')]:
        v=doc['subsets'][s]
        subgroup.append([title,v['n'],*[pretty(v['estimates'][k]['median'][0]) for k in METHODS]])
    control=[]
    for key,x in doc['fields']['fields'].items():
        def format(z):
            m=x['modes'][z]
            return ' / '.join(str(m[k]) for k in ['zero','beyond','limit'])
        control.append([key,x['known'],x['absent'],x['zero'],format('D0'),format('D1'),format('D2')])
    omitted='、'.join(k+' '+str(n)for k,n in sorted(doc['fields']['skipped'].items()))
    block=['# 锁票后与来源参考的距离','',
        '[执行约定](translation-plan.md) · [统计](post.json) · [分区复核](regions.md) · [与美感有关的盲评](counts.md)','',
        '照片刚入组时，两组看见的是同一原片。所有验收结束，才用来源参考去量明暗和颜色。D 系列额外知道作者用过哪些数字。两组手写稿没有这项信息。接近某一位的成片，不能证明观众一定更喜欢。','',
        '## 先核对同图','',
        *md(['来源','题单','通过','未通过原因'],checks),
        '参考为 PPR10K 的 C 版、FiveK 专家 C 的 RSFNet 研究渲染、S24 的设备风格 0。逐张检查尺寸、原始方向与其它七种方向、亮度布局、梯度和两像素内错位。不旋转、不裁剪、不修正位置。未通过只排除在本节误差之外，保留该图的盲评。[判定代码](../alignment.cjs)把相似度用于配准核验，完全不参与选稿。','',
        '## 三类照片的同位置误差','',
        '原片 O、新稿 Q、旧稿 B。D0 复制数字，D1 只调整曝光的单位，D2 再用色卡对齐对比度和饱和度。只向已有渲染的研究缩图应用少数设置。无法得出 RAW 重显影或某个真实软件等价于手机的结论。','',
        '单位是 8 位编码级。先逐像素取差的绝对值，按图求均值，表中为各图中位数。暗面与亮面固定按原片亮度排序的两端四分之一，分位边界同值像素按比例分配。亮度用 0.2126 R + 0.7152 G + 0.0722 B，红蓝差为 R−B，绿偏差为 G−(R+B)/2，通道差为最大通道减最小通道。','',
        *md(['来源','操作','张',*METRICS],levels),
        '## 对每张图求差','',
        '第一种做法的误差减第二种的误差，负数代表第一种更接近参考。统计三个方向时看亮度误差的千分位记录，像素同属于误差相同的一部分。每列最后报配对差的中位数，可能与上两行的中位数之差不同。','',
        *md(['来源','比较','像素同','更近','相同','更远',*METRICS],pairs),
        '## 亮暗端的代价','',
        '每张图看任一通道抵达边界的像素比例，单位为百分比，表中是中位数。与参考之差按图分别求百分点差再取中位数。最后两列数有任何一个像素新增触底或触顶的照片张数。边界像素未必都是缺陷。','',
        *md(['来源','操作','≤5','≥250','=0','=255','≤5 差','≥250 差','新增 0','新增 255'],clips),
        '## 直接使用旧目录的限制','',
        '下表仅核对 100 份 FiveK 设置。斜线分隔的三项依次是非零值取整成零、真值超范围、取整后仍需限幅。后两项可能重叠。缺失未赋值。整半格向远离零的方向取整。','',
        *md(['字段','存在','缺省','明确为零','D0','D1','D2'],control),
        '核对过、没有迁移的字段和出现次数为 '+omitted+'。字段存在不等于刻意改动。现代滑杆与旧字段的区别见[目录核验](archive.md)。','',
        '下列为额外分组的亮度误差中位数，第一组和第二组事前指定，第三组用于检查限幅的影响。各行可能重叠。少量样本只保留计数和读数。','',
        *md(['条件','张',*METHODS],subgroup),
        '三种来源采集条件和参考目的不同，数值只适合相同来源内部比较。保留原片时，相对原片的误差变化按零计。因参考改变决定或重新调参会引入事后偏差，本表不会写回任何稿件。','']
    return '\n'.join(block)
def save(record=False):
    data=list(union_rows())
    doc=rederive(data)
    windows=regions(data)
    save_or_check(ROOT/'post.json',doc,record)
    save_or_check(ROOT/'regions.json',windows,record)
    write('reference.md',describe(doc),record)
    write('regions.md',region_table(windows,data),record)
    return doc,windows
if __name__=='__main__':
    assert sys.argv[1:]in ([],['--record'])
    report,regions_data=save(len(sys.argv)>1)
    print(report['status'],regions_data['additional'])
