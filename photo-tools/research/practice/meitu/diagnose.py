"""Blind-stage summaries only. No reference cache, rating automation, or mobile claims."""
from collections import Counter,defaultdict
from statistics import median
from verify import ROOT,catalog,keyed,lines,save_or_check

LABEL={'portrait':'人像','mobile':'手机','scene':'多场景','new':'新题','paired':'同题','reserve':'留出'}
GROUPS=['portrait','scene','mobile']
CODES=['W','L','same','display','T','R','split']
def preview(ev,k,profile='base'):
    if k=='O':
        return {'areas':ev['source'],'all':dict(n=ev['M']['base']['all']['n'],
                    shift=0,abs=0,newFull=0,newBlack=0,atTop=0,atBottom=0,shadows=0,lights=0)}
    if k=='P':return ev['P']
    return ev[k][profile]

def differential(ev,k,profile='base'):
    sel=preview(ev,k,profile)
    whole=sel['all']
    def delta(region,key):
        a=sel['areas'][region][key]
        b=ev['source'][region][key]
        return round(a-b,3) if a is not None and b is not None else None
    d={name:whole[name] for name in ('shift','abs','shadows','lights')}
    d.update({f:round(100*whole[f]/whole['n'],3) for f in ('newFull','newBlack','atTop','atBottom')})
    for j,label in enumerate(('focus','guide','guard')):
        for i,code in enumerate(('Y','Spread','RB','Colour','G','Edge','Low','High')):
            d[label+code]=delta(j,i)
    return d

def settings(steps):
    values={}
    for entry in steps['logs']:
        assert not set(values)&entry['settings'].keys()
        values.update(entry['settings'])
    return values

def collect(confirm=False,stress=True):
    c,j,begin,end=('d','k',26,50) if confirm else ('c','j',1,25)
    pool=[q for q in catalog() if begin<=int(q['cell'])<=end]
    def load(name):
        return [r for i in range(begin,end+1) for r in lines(f'{name}/{i:02d}')]
    if confirm:
        old_drafts=keyed(load('control/authors'))
        old_meters=keyed(load('control/measure'))
        old_stages={(t['id'],t['key']):t for t in load('control/steps')}
        old_choices=keyed(lines('decisions/e'))
    drafts=keyed(load('authors'));meters=keyed(load('measure'))
    stages={(t['id'],t['key']):t for t in load('steps')}
    choices=keyed(lines('decisions/'+c))
    tests=defaultdict(dict)
    for r in lines('comparisons/'+j):tests[r['id']][r['test']]=r
    panels={}
    for phase in [c,j]+(['e'] if confirm else (['s'] if stress else [])):
        panels[phase]=defaultdict(list)
        for r in lines('votes/'+phase):panels[phase][r['id']].append(r)
    assert set(drafts)==set(meters)==set(choices)==set(tests)=={q['id'] for q in pool}
    rows=[]
    for q in pool:
        key=q['id']
        d=drafts[key];v=choices[key];e=meters[key]
        t={i:stages[key,i] for i in 'MN'}
        params={i:settings(t[i]) for i in t}
        S,Q=v['S'],v['Q']
        assert S==d['S'] and len(panels[c][key])==2
        combined={k:differential(e,k) for k in ('OMNP' if q['wave']=='paired' else 'OMN')}
        independent=v['independent']
        common=independent[0] if independent[0]==independent[1] else 'split'
        assert Q==(S if common in ('split','T') or v['repeat'] else common)
        response=None
        if q['wave']=='new' and stress:
            pair=sorted(panels['s'].get(key,[]),key=lambda r:r['pass'])
            if Q=='O':
                assert len(pair)==0
                response='unchanged'
            else:
                assert len(pair)==2
                a,b=pair
                if len(set(a['tiles']))<3:response='repeat'
                elif a['selected']!=b['selected']:response='split'
                else:response=a['selected'].split('/')[-1]
        result={k:r['result'] for k,r in tests[key].items()}
        old=None
        if confirm:
            u=old_choices[key]
            oldlog={i:old_stages[key,i] for i in 'MN'}
            old=dict(a=old_drafts[key],ev=old_meters[key],log=oldlog,params={k:settings(v) for k,v in oldlog.items()},
                    S=u['S'],Q=u['Q'],choice=u)
            assert old['S']==old['a']['S'] and len(panels['e'][key])==2
            assert u['key']['O']==v['key']['O']
        rows.append(dict(**q,a=d,ev=e,log=t,params=params,S=S,Q=Q,choice=v,
                    independent=common,results=result,tests=tests[key],delta=combined,response=response,
                    review={phase:m.get(key,[]) for phase,m in panels.items()},control=old))
    return rows

def count_verdicts(rows,key):
    values=Counter(q['results'][key] for q in rows)
    assert set(values)<=set(CODES)
    return [len(rows),*(values[k] for k in CODES),values['W']-values['L']]

def percentile(rows,name):
    vals=[z[name] for z in rows if z[name] is not None]
    if not vals:return '—'
    return f'{median(vals):+.1f}'.replace('-0.0','0.0').replace('+0.0','0.0')

def line(*cols):
    return '| '+' | '.join(map(str,cols))+' |'
def md(head,body):
    return [line(*head),line(*(['---']*len(head))),*(line(*a) for a in body),'']
def sorted_count(values,keys):
    c=Counter(values)
    assert set(c)<=set(keys),c
    return [c[k] for k in keys]
def zones(rows,fn):
    out=defaultdict(list)
    for r in rows:out[fn(r)].append(r)
    return sorted(out.items())
def display_counts(rows,confirm):
    group='留出' if confirm else '首测'
    primary=['reserve-QB','reserve-QO','reserve-QM','reserve-QS','reserve-SU','reserve-BO'] if confirm else ['new-QO','paired-SP','paired-QP','main-QM','main-QS']
    header=['对照','分组','总数','胜','负','像素同','显示同','同平','皆弃','分歧','净胜']
    vals=[]
    for key in primary:
        subset=[q for q in rows if key in q['results']]
        assert subset
        for part,sub in [('合计',subset)]+[(LABEL[g],ss) for g,ss in zones(subset,lambda r:r['group'])]:
            vals.append([key,part,*count_verdicts(sub,key)])
    return ['# '+group+'逐项复核','',
        '每行从对照的左项看，只有两轮明确同选同版才计胜负。像素同、显示同、同平、皆弃、分歧都留在分母。以下分组和换位检查只作描述，不增加主检验。各来源来自同一研究的不同小样，不能代表所有同类照片。','',
         *md(header,vals)]
def voting(rows,confirm):
    box=[]
    stages={'a':'制稿初选','d' if confirm else 'c':'独立复选','k' if confirm else 'j':'成对验收'}
    if not confirm:stages['s']='响应复核'
    else:
        stages={'a':'修订初选','b':'对照初选','d':'修订复选','e':'对照复选','k':'成对验收'}
    for stage,label in stages.items():
        if stage=='a':allv=[q['a']['vote'] for q in rows]
        elif stage=='b':allv=[q['control']['a']['vote'] for q in rows]
        else:allv=[o['vote'] for q in rows for o in q['review'][stage]]
        box.append([label,len(allv),*sorted_count([v['at'] for v in allv],'ABCTR'),
                    *sorted_count([v['conf'] for v in allv],['高','中','低'])])
    summary=['## 评者看到了什么','','成对验收只有 A、B 两个位置，另可选 T 平手、R 均不留。每个实际展示画面对每轮只计一次，复用票不重复累计。作者看过原片，初选不能当作独立验收。','',
        *md(['环节','票数','A','B','C','T','R','高','中','低'],box)]
    vals=[]
    for wave,part in zones(rows,lambda q:q['wave']):
        for key,label in [('S','制稿初选'),('independent','另两票'),('Q','最终保留')]:
            vals.append([LABEL[wave],label,*sorted_count([q[key] for q in part],['O','M','N','T','split'])])
        if confirm:
            for key,label in [('S','初选'),('Q','最终保留')]:
                vals.append(['留出对照',label,*sorted_count([q['control'][key] for q in part],['O','M','N','T','split'])])
    summary+=md(['题组','取舍','原片 O','第一稿 M','另一稿 N','均平','分歧'],vals)
    vals=[]
    comp='reserve-QS' if confirm else 'main-QS'
    for conf in ['高','中','低']:
        s=[q for q in rows if q['a']['vote']['conf']==conf]
        n=[q for q in s if q['S']!=q['Q']]
        vals.append([conf,len(s),*count_verdicts(n,comp)])
    summary+=['## 哪些改选值得保留','','只在另两位评者明确同意时才改选。下表仅统计实际改选的胜负，同时列出各信心层的总题数。','',
        *md(['初选信心','总数','改选','胜','负','像素同','显示同','同平','皆弃','分歧','净胜'],vals)]
    return summary

def light_bins(rows,confirm):
    items=[]
    cols=['shift','shadows','lights','focusY','guideY','guardY','guardSpread','guardColour']
    for k,label in [('M','第一稿'),('N','另一稿'),('Q','复选留用')]:
        records=[(q,q['Q'] if k=='Q' else k) for q in rows]
        records=[(q,i) for q,i in records if i!='O']
        for level in range(3):
            part=[(q,j) for q,j in records if min(2,len(q['ev'][j]['lights']))==level]
            if not part:continue
            metrics=[q['delta'][j] for q,j in part]
            n=len(part)
            bound=sum(q['ev'][j]['base']['all']['newFull']*100>=q['ev'][j]['base']['all']['n'] for q,j in part)
            items.append([label,['0','1','≥2'][level],n,*[percentile(metrics,m) for m in cols],bound])
    tables=['## 同向提亮与环境代价','',
        '计数针对亮度、曝光、光感、暗部、智能补光、自然光、弱光、逆光为正的种类。复选留用只包括实际改过的稿。所有改变量为按张中位数。暗像素、亮像素按原片编码亮度低于 64、至少 192 分组，无对应像素的项不参与该列。目标、参照与保护按作者原框，框可能重叠。保护明暗距使用同一组原片高低亮像素。色彩跨度为 RGB 最大减最小。最后一列为有至少 1% 像素从未满变为任一通道满值的照片数。','',
        *md(['稿','项数','张','全图','暗像素','亮像素','目标','参照','保护','保护明暗距','保护色彩跨度','新触顶≥1%'],items)]
    comparison='reserve-QO' if confirm else 'new-QO'
    active=[q for q in rows if comparison in q['results'] and q['Q']!='O']
    bins=[]
    for num in range(3):
        d=[q for q in active if min(2,len(q['ev'][q['Q']]['lights']))==num]
        w,l=([q['id'] for q in d if q['results'][comparison]==x] for x in 'WL')
        bins.append([['0','1','≥2'][num],*count_verdicts(d,comparison),
                     '、'.join(w[:4]) or '—','、'.join(l[:4]) or '—'])
    tables+=['只看有改动的新题，与原片对照。顺序列出同档最先出现的最多四例，避免只列顺眼的案例。每档有不同类型与难度，不把胜负归因于某个控件。','',
        *md(['正向项','有改动','胜','负','像素同','显示同','同平','皆弃','分歧','净胜','胜例','负例'],bins)]
    return tables

def group_effects(rows):
    bygroup=defaultdict(list);used=Counter()
    for q in rows:
        k=q['Q']
        if k=='O':continue
        used.update(q['params'][k].keys())
        for e in q['log'][k]['logs']:
            def change(x,y):
                return abs(x[0]-y[0]) if x[0] is not None and y[0] is not None else None
            ref=q['ev'][k]['base']['areas']
            bygroup[e['group']].append(dict(add=e['addition']['abs'],end=e['marginal']['abs'],
                focus=change(ref[0],e['offAreas'][0]),guard=change(ref[2],e['offAreas'][2]),
                colour=abs(ref[2][3]-e['offAreas'][2][3])))
    data=[]
    labels={'light':'明暗','assist':'辅助光','colour':'基础色彩','hsl':'HSL','split':'色调分离','finish':'细节和暗角'}
    for key,name in labels.items():
        g=bygroup[key]
        data.append([name,len(g),*[percentile(g,k) for k in ['add','end','focus','guard','colour']]])
    return ['## 去掉一组会差多少','',
        '仅统计 Q 中启用了该组的照片。按固定分析顺序加入一组，再另从最终配方中撤掉同一组，两种结果都从原片重算。前两项为全图逐像素亮度绝对差均值的按张中位数，区域项为最终与撤项后区域均值之绝对差的按张中位数。分组受参数联动影响，不能相加，也无法用这些数来预测手机的处理顺序。','',
        *md(['分组','张','加入时','最终撤掉','目标亮度','保护亮度','保护色彩跨度'],data),
        '按最终实际启用的张数排序，未使用的字段不列。','',
        *md(['字段','张数'],used.most_common())]

def sensitivity(rows):
    result=[]
    subset=[q for q in rows if q['wave']=='new']
    for label,group in [('全部',subset)]+[(LABEL[k],ss) for k,ss in zones(subset,lambda q:q['group'])]:
        result.append([label,len(group),*sorted_count([q['response'] for q in group],
                       ['unchanged','repeat','O','mild','strong','T','split'])])
    return ['## 改变响应强度','',
       '以同一组参数生成较弱和较强两档近似响应，和原图一起展示给另外两个独立会话。未改不再展示，重复另列。两轮同选弱稿不表示两轮都认为强稿输给原图，反之亦然。不是手机实测。','',
       *md(['组','张','未改','重复','同选原片','同选弱','同选强','均平','分歧'],result)]

def arm_differences(rows):
    body=[]
    for group,part in [('合计',rows)]+[(LABEL[g],ss) for g,ss in zones(rows,lambda q:q['group'])]:
        for label,samples in [('原流程',[q['control'] for q in part]),('修订',part)]:
            changes=[r for r in samples if r['Q']!='O']
            variants=[r['ev'][r['Q']] for r in changes]
            values=[differential(r['ev'],r['Q']) for r in changes]
            counts=[sum(len(v['lights'])==i for v in variants) for i in (0,1)]
            counts.append(len(variants)-sum(counts))
            n=sum(v['base']['all']['newFull']*100>=v['base']['all']['n'] for v in variants)
            body.append([group,label,len(samples)-len(changes),*counts,
                *(percentile(values,k) for k in ['shift','abs','shadows','lights']),n])
    summary=['## 同一批照片，两个流程的作用范围','',
       '上方的分区、撤组和字段表对应修订组。这里取各自最终保留的方案，按同一原片的全幅像素统计。两组作者点击的内容框不一定相同，不直接相减。原片另计，亮度变化与新增触顶均只统计实际有改动的照片。','',
       *md(['题组','流程','未改','提亮 0 项','1 项','至少 2 项','亮度','绝对变化','暗像素','亮像素','新触顶≥1%'],body)]
    bins=[]
    for name,tag in [('两组都改',(True,True)),('仅修订组改',(True,False)),('仅原流程改',(False,True)),('都留原片',(False,False))]:
        subset=[q for q in rows if (q['Q']!='O',q['control']['Q']!='O')==tag]
        bins.append([name,*count_verdicts(subset,'reserve-QB')])
    return summary+md(['两组最终选择','张','胜','负','像素同','显示同','同平','皆弃','分歧','净胜'],bins)

def write_report(confirm=False,record=False):
    rows=collect(confirm)
    summary=display_counts(rows,confirm)+voting(rows,confirm)+light_bins(rows,confirm)+group_effects(rows)
    if not confirm:summary+=sensitivity(rows)
    else:summary+=arm_differences(rows)
    text='\n'.join(summary).rstrip()+'\n'
    p=ROOT/('confirmation-details.md' if confirm else 'details.md')
    if record and not p.exists():
        with p.open('x',encoding='utf-8') as f:f.write(text)
    assert text==p.read_text(encoding='utf-8'),p
    print('Verified',p.name,'cases',len(rows))

if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser()
    parser.add_argument('--record',action='store_true')
    parser.add_argument('--reserve',action='store_true')
    args=parser.parse_args()
    write_report(args.reserve,args.record)
