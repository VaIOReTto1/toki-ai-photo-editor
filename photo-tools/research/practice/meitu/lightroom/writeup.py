"""Generate text-only per-case audit notes and feed the offline study reader."""
from collections import Counter,defaultdict
from pathlib import Path
import csv,json,sys,html
from hsl import effect,degree
from results import ROOT,records,compute,write,md,PAIRS,LABEL,GROUPS,nick,pv
from post import union_rows,REF_NAMES,METHODS,STATUS,regions,NAMES

MIGRATION=json.loads((ROOT/'migration.json').read_text())
KEY={'O':'原片','M':'第一稿','N':'第二稿','T':'难分','R':'都不留'}
RESULT={'W':'胜','L':'负','same':'原生像素相同','display':'显示相同','split':'两轮分歧','T':'均平','R':'均弃'}
STEPS={'light':'基础明暗','assist':'辅助光','colour':'全局颜色','hsl':'单色','split':'分离色调','finish':'细节与边缘'}
POOL={'PPR10K':'PPR10K','daylight':'日光','indoor':'室内','sunset/sunrise':'日出与日落'}
LABELS={'W':'前者','L':'后者','R':'均不留','T':'难分'}
def fmt(n):
    return '—' if n is None else f'{n:+.2f}' if abs(n)>=.005 else '0'
def settings(z):
    return [k+' '+('+'if v>0 else'')+str(v)for k,v in z.items()]
def compact(step):
    return [q for k in step['logs']for q in settings(k['settings'])]
def safe(s):
    return html.escape(str(s),quote=False).replace('|','&#124;').replace('[','&#91;').replace(']','&#93;').replace('`','&#96;').replace('*','&#42;').replace('\\','&#92;')
def ranked(v):return v['vote']['conf']+'把握，'+v['vote']['reason']
def get_votes(k):
    d=defaultdict(list)
    for v in records('votes/'+k):d[v['ticket']].append(v)
    for pair in d.values():
        pair.sort(key=lambda t:t['pass'])
        assert [t['pass']for t in pair]==[1,2]
    return dict(d)
def workflow(entry,panels):
    a,m,c,t=entry
    v=panels[a['id']]
    calls=['初选'+KEY[a['S']]+'，'+ranked(a)]
    calls.extend(f"复选{r['pass']}选{KEY[r['selected']]}，"+ranked(r)for r in v)
    choice=c['Q']
    desc=f"两张复选票均选{KEY[choice]}，"if c['independent']==[choice]*2 and not c['repeat']else "复选未满足换稿条件，"
    desc+=('改选'if choice!=a['S']else'保留')+KEY[choice]+'。'
    used=compact(t[choice]) if choice!='O'else[]
    notes=[]
    for key in 'MN':
        opts=a['options'][key]
        notes.append([opts['reason'],'、'.join(compact(t[key]))])
    return dict(pick=choice,intent=a['intent'],used=used,decision=desc,review=calls,drafts=notes)
def trial_notes(q,panels):
    title=PAIRS[q['pair']]+' · '+RESULT[q['result']]
    if not q['ticket']:return [title+'，按约定计零分。']
    return [title]+[f"第{v['pass']}轮选{LABELS[k]}，"+ranked(v)for v,k in zip(panels[q['ticket']],q['votes'])]
def brief_zone(z):
    if not z:return ''
    a,b=z['region'];t=z['difference']
    return f"两处方向相反。{z['owner']}组的{NAMES[a]}和{NAMES[b]}框，参考比原片分别变化 {fmt(t[0])} 和 {fmt(t[1])} 级。两处平均绝对误差，原片 {z['error']['O']:.1f}、新稿 {z['error']['Q']:.1f}、旧稿 {z['error']['B']:.1f}。"
def costs(row):
    from orientation import flags
    info=[]
    side=flags().get(row['q']['id'])
    if side:info.append('方向待核。'+side[1]+' 盲评和两次复看都维持资料原方向。')
    for label,arm in [('新','new'),('旧','old')]:
        a,m,c,t=row[arm];key=c['Q']
        if key=='O':
            info.append(label+'流程选原片，三个框不变。')
            continue
        res=m[key]['base']
        change=[fmt(v[0]-s[0])for v,s in zip(res['areas'],m['source'])]
        info.append(f"{label}稿整幅亮度 {fmt(res['all']['shift'])}，本组目标、参照、保护处分别 "+'、'.join(change)+'。')
        h=effect(row,arm)
        if h:
            changes='、'.join(f'{degree(d):.1f}'for d in h['values'])
            info.append(label+'稿相对撤掉 HSL，目标、参照和保护框的颜色变化各为 '+changes+' 级。读数取红蓝差与绿偏差中变动较大的一项。')
    r=row['ref'];label=REF_NAMES[row['q']['group']]
    if r['status']=='pass':
        names=[k for k in METHODS if k in r['errors']]
        info.append(label+' 的同位置平均绝对亮度误差，'+'、'.join(METHODS[k]+' '+f"{r['errors'][k]['mae'][0]:.2f}" for k in names)+'。')
        if 'moves'in r:
            info.append('六栏复看（已知参考和误差）。'+safe(MIGRATION[row['q']['id']]))
            info.append('目录对照只用四个可读项目中有记录的值。实际调节还可能涉及白平衡、曲线和不同的渲染起点。')
    else:info.append(label+' 未纳入误差统计，原因是'+STATUS[r['status']]+'。原有盲评照计。')
    if row['q']['id']=='L252':
        info.append('复核更正。撤回笔记里推测为逆光，现有小样只能确认湿毛和水珠反光强，无法确定光源方向。')
    return info

def topics(source):
    names=json.loads((ROOT/'topics.json').read_text())
    assert len(names)==len(set(names.values()))==300
    assert set(names)==set(source)
    assert all(4<=len(name)<=22 and all('\u3400'<=c<='\u9fff' for c in name)for name in names.values())
    return names

def topic_index(cards):
    out=['# 按具体画面查 300 张笔记','',
         '[试验说明](README.md) · [分组索引](index.md) · [离线搜索](study.html) · [原始抽样标签](inputs.tsv)','',
         '题名在锁票后依据逐张读图和复核笔记另拟，便于按具体光线、材质或情境查找。原始小类只用于抽样，例如 L042 被抽样表归入动物，画面要看的是暗树干前后的黄叶。保留原表，不把旧标签当作看见的对象。来源分组、票数、单段参数和参考图均不改变。','',
         '点图号可以查看两套构思、调节与撤回。胜负是两轮验收对相同画面的选择，第一列结果为新流程对上一轮方法，第二列为新流程对原片。“保留”代表新流程就选了原片。“分歧”包含胜负各一轮或一轮选稿另一轮难分等情况。没有美图实机渲染。','']
    names={**RESULT,'same':'同图','display':'同显示'}
    for group in GROUPS:
        subset=[z for z in cards if z['group']==group]
        assert len(subset)==100
        items=[]
        for z in subset:
            i=z['id']
            lab=f"[{i}](cases/{(int(i[1:])+11)//12:02d}.md#{i.lower()})"
            chosen=KEY[z['new']['pick']]
            end='保留' if z['new']['pick']=='O'else names[z['original']]
            items.append([lab,z['category'],chosen,names[z['main']],end,z['learning']['clarity']])
        out+=['## '+LABEL[group],'']+md(['图号','复盘题名','新组选稿','比旧方法','比原片','撤回后差异'],items)
    return '\n'.join(out)

def case_rows(items,rows,windows,comments):
    from close_notes import load,inspect
    insights=load()
    titles=topics({item['q']['id']for item in items})
    stages={k:get_votes(k) for k in 'dek'}
    by=defaultdict(dict)
    for r in rows:
        assert r['pair']not in by[r['id']]
        by[r['id']][r['pair']]=r
    for item in items:
        q=item['q'];i=q['id'];v=by[i]
        new=workflow(item['new'],stages['d'])
        old=workflow(item['old'],stages['e'])
        assert set(v)==set(PAIRS)
        reasons=[]
        for k in ['QB','QO','BO']:
            reasons+=trial_notes(v[k],stages['k'])
        extra=comments.get(i)
        critique=' '.join(extra[k]for k in ['observed','tradeoff','action'])if extra else''
        yield dict(id=i,group=q['group'],category=titles[i],main=v['QB']['result'],
           original=v['QO']['result'],prior=v['BO']['result'],new=new,old=old,votes=reasons,
           info=costs(item),review=critique,learning=inspect(insights[i],item),zone=brief_zone(windows.get(i))),v
def row_values(t):
    return '、'.join(fmt(k[0])for k in t)
def render_arm(which,c,v):
    a,m,decision,t=c
    out=['#### '+which+'流程','',safe(v['intent']),'']
    boxes=[]
    for j,role in enumerate(NAMES):
        box=a['boxes'][j]
        p,q=m['source'][j],v['pick']
        z=p if q=='O'else m[q]['base']['areas'][j]
        boxes.append([role,' '.join(map(str,box)),m['n'][j],f'{p[0]:.2f}',f'{z[0]:.2f}',fmt(z[0]-p[0]),fmt(z[2]-p[2]),fmt(z[3]-p[3])])
    out+=md(['位置','框','像素','原亮度','入选亮度','变化','红蓝差变化','通道差变化'],boxes)
    for j,k in enumerate('MN'):
        out+=['**'+KEY[k]+'**　'+safe(v['drafts'][j][0]),'']
        chain=[]
        final=m[k]['base']
        for log in t[k]['logs']:
            off=log['offAreas']
            shift='、'.join(fmt(v[0]-p[0])for v,p in zip(off,final['areas']))
            change=log['marginal']
            chain.append([STEPS[log['group']],'、'.join(settings(log['settings'])),
                      fmt(log['addition']['shift']),fmt(-change['shift']),shift,
                      f"{log['marginal']['abs']:.2f}"])
        out+=md(['操作','参数','加上后整幅','撤回后整幅','撤回后三处','撤回平均绝对差'],chain)
        out+=[f"本稿整幅亮度变化为 {fmt(final['all']['shift'])}，其中输入小于 64 或不低于 192 的位置分别变化 {fmt(final['all']['shadows'])} 和 {fmt(final['all']['lights'])}。任一通道新增触底和触顶的像素数为 {final['all']['newBlack']} 和 {final['all']['newFull']}。",'']
    out+=['- '+safe(s)for s in v['review']]+['',v['decision'],'']
    return out
def render_case(entry,r,trials,panels):
    ref=entry['ref']
    i=r['id']
    text=[f"### {i}",'',
          f"**{LABEL[r['group']]} · {r['category']}**　"+'新流程最终选'+KEY[r['new']['pick']]+'，旧流程最终选'+KEY[r['old']['pick']]+'。','']
    if r['review']:text+=['**复看**　'+safe(r['review']),'']
    lesson=r['learning']
    text+=['#### 逐图核对　'+safe(lesson['title'])+'　·　变化'+lesson['clarity'],'']
    text+=['- '+safe(x)for x in lesson['body']]+['']
    text+=render_arm('新',entry['new'],r['new'])
    text+=render_arm('旧',entry['old'],r['old'])
    text+=['#### 匿名验收','']
    seen=set()
    for k in ('QB','QO','BO','SU','QM','QS'):
        v=trials[k]
        mark=v['ticket']
        if not mark:text.append('- '+trial_notes(v,panels)[0])
        elif mark in seen:
            text.append('- '+PAIRS[k]+' · '+RESULT[v['result']]+'。复用同一画面对 '+mark+'。')
        else:
            seen.add(mark)
            z=trial_notes(v,panels)
            text+=['- '+z[0]+'（'+mark+'）',*['  - '+safe(u)for u in z[1:]]]
    text+=['','#### 锁票后对照','',*r['info'],'']
    if r['zone']:text+=[r['zone'],'']
    if ref['status']=='pass'and 'moves'in ref:
        x=ref['moves']
        text+=['这张对应的专家 C 有效读数为 '+'、'.join(k+' '+v for k,v in x['known'].items())+'。缺失项未迁移。','']
        tab=[]
        for k in METHODS:
            u=ref['errors'][k]
            label='—'if k not in x['hypotheses']else '、'.join(settings(x['hypotheses'][k]['settings']))
            tab.append([METHODS[k],label,*[f'{v:.2f}'for v in u['mae']+u['tails']]])
        text+=md(['方法','对照用参数','亮度误差','红蓝差','绿偏差','通道差','暗面','亮面'],tab)
    return text

def overview(data,cases,request):
    p=data['primary']['QB']
    n=p['n']-p['decisive']
    summary=f"新稿只多读了一份显影经验，两组最终稿在 {p['n']} 张照片上逐张对比。{nick(p['decision'])}。"
    scope=f"全体净胜率 {p['rate']:+.1%}。按 25 组制稿复核，采用的双侧 p 值为 {pv(p['p'])}。未分胜负含 {p['split']} 张分歧、{p['tie']} 张两轮均平、{p['reject']} 张两轮均弃、{p['same']+p['display']} 张画面相同。"
    ob=data['descriptive']['QO'];old=data['descriptive']['BO']
    caution=f"对原片的附带比较，新流程 {ob['w']} 胜 {ob['l']} 负，旧流程 {old['w']} 胜 {old['l']} 负。两组都有机会保留原片。评审使用同一模型的独立会话，结果不能代表你的偏好或美图手机实机效果。"
    examples=[]
    for g in GROUPS:
        ids=[i for h,why,i in request['main'] if h==g and i and why in ('W','L')]
        if ids:examples.append([LABEL[g]+' · 复看',ids])
    if request['losses']:examples.append(['新输原片 · 首批',request['losses'][:6]])
    if not examples:examples=[['首批实际记录',[r['id']for r in cases[:2]]]]
    return dict(finding=summary,scope=scope,caution=caution,
        stats=[['新稿获胜',str(p['w']),'两轮都选新稿'],['旧稿获胜',str(p['l']),'两轮都选旧稿'],['未分胜负',str(n),'保留在分母中']],examples=examples)
def reviews(picks,zones):
    wanted=set(picks['unique'])|{k for k in zones['additional'].values()if k}
    notes=json.loads((ROOT/'visual.json').read_text())
    assert set(notes)==wanted
    for q,t in notes.items():
        assert set(t)=={'observed','tradeoff','action'}
        assert all(len(s)>=9 and s.strip()==s for s in t.values())
    assert len({v['action']for v in notes.values()})==len(wanted)
    return notes
def save(record=False,emit=False):
    doc,trials,source=compute()
    request=json.loads((ROOT/'review-plan.json').read_text())
    z=json.loads((ROOT/'regions.json').read_text())
    review=reviews(request,z)
    data=list(union_rows())
    assert z==regions(data)
    generated=list(case_rows(data,trials,z['samples'],review))
    assert len(generated)==300
    cards=[q for q,t in generated]
    for row in cards:
        q=source[row['id']]
        if q['group']=='mobile':row['info'].append('抽样时段或环境为'+POOL[q['pool']]+'。')
    if emit:
        print(json.dumps(dict(notes=overview(doc,cards,request),rows=cards),ensure_ascii=False))
        return
    byid={r['id']:t for r,t in generated}
    panels=get_votes('k')
    write('topics.md',topic_index(cards),record)
    index=['# 每张照片的打算、操作与评语','',
       '[按画面查](topics.md) · [读本](study.html) · [逐图核对](close.md) · [六栏复看](migration.md) · [主比较](counts.md) · [局部复核](regions.md) · [测量方法](reference.md)','',
       '100 张人像、100 张多场景、100 张手机照片按每组各四张交错出题。每组完整保留两种方法、四个候选的参数与撤回影响。这里不分发原图或参考图。','']
    listing=[]
    for k in range(25):
        block=cards[12*k:12*k+12]
        title=block[0]['id']+' 至 '+block[-1]['id']
        path=f'cases/{k+1:02d}.md'
        listing.append([f'[{title}]({path})',sum(bool(z['review'])for z in block),
                *[sum(q['main']==r for q in block)for r in ('W','L','split')],sum(q['new']['pick']=='O'for q in block)])
        out=['# '+title,'','[全部图号](../index.md) · [题名](../topics.md) · [盲评](../counts.md) · [参考](../reference.md)','',
          '图框为从左上角起算的百分比，依次为左、上、右、下。三处依次指目标、参照和保护。每种方法不同，不能把两组不同的框直接相减。下方每行“加上后”是累积调节时这一步的整图亮度差。“撤回后”是从完整稿单独撤回这一组时的亮度差。最后一列为撤回的逐像素亮度绝对差均值，单位均为 8 位编码级。','',
          '每稿是一次导入，分组仅用于诊断。零值略去，完整新稿文字在[离线读本](../study.html)。保留原片无需导入任何操作。来源参考在验收完成后才打开。','']
        for i,q in enumerate(block):
            item=data[12*k+i]
            assert q['id']==item['q']['id']
            out+=render_case(item,q,byid[q['id']],panels)
        write(path,'\n'.join(out),record)
    index+=md(['图号','重点复看','新胜','旧胜','分歧','新稿保留原片'],listing)
    write('index.md','\n'.join(index),record)
    print('All audit cards checked',len(cards),'review notes',len(review))
if __name__=='__main__':
    assert sys.argv[1:]in ([],['--record'],['--json'])
    save('--record'in sys.argv,'--json'in sys.argv)
