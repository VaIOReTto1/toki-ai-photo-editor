"""Complementary cases. Preserve all options, both judges, the old choice, and one paste block."""
import json,re,sys
from collections import defaultdict,Counter
from results import ROOT,records,compute,keyed,lines,write
from diagnose import differential,settings,zones,LABEL,GROUPS,md
from cards import (paragraph,abbr,KEYS,STATUS,safe,bands,ballot_line,operation_table,
                   describe,save)
from functools import lru_cache
@lru_cache(maxsize=1)
def allrows():
    _,observations,source=compute()
    tests=defaultdict(dict)
    for r in observations:tests[r['id']][r['test']]=r
    replays=defaultdict(lambda:defaultdict(list))
    for phase in 'cj':
        for r in records('votes/'+phase):replays[r['id']][phase].append(r)
    chosen=keyed(records('decisions/c'))
    out=[]
    for cell in range(1,26):
        t=f'{cell:02d}'
        prior=keyed(lines('../selection/authors/'+t))
        steps={(r['id'],r['key']):r for r in records('steps/'+t)}
        meas=keyed(records('measure/'+t))
        for a in records('authors/'+t):
            i=a['id']
            q=source[i]
            assert int(q['cell'])==cell
            old=prior[q['previous']]
            ch=chosen[i]
            baseline=old['initial']['at']
            ev=meas[i]
            assert baseline==ch['old']
            assert old['source']==q['pixels'] and old['options'][baseline]['pixels']==ev['P']['pixels']
            logs={k:steps[i,k] for k in 'MN'}
            data=dict(**q,a=a,control=None,S=ch['S'],Q=ch['Q'],choice=ch,old=old,ev=ev,
                      log=logs,params={k:settings(logs[k])for k in 'MN'},review=replays[i],
                      tests=tests[i],results={kk:v['result']for kk,v in tests[i].items()},
                      delta={k:differential(ev,k)for k in 'OMNP'})
            for k in 'MN':paragraph(data,k)
            out.append(data)
    assert [q['id'] for q in out]==[f'X{n:03d}' for n in range(1,301)]
    return out

def fixed(rows):
    return {(g,w):next((q['id']for q in rows if q['group']==g and q['results']['x-QP']==w),None)
            for g in GROUPS for w in ['W','L']}
def own_notes(rows):
    ids={v for v in fixed(rows).values() if v}
    texts=json.loads((ROOT/'comments.json').read_text(encoding='utf8'))
    assert set(texts)==ids and all(len(v)>=25 and '\n' not in v for v in texts.values())
    return texts
def article(q,notes):
    i=q['id'];k=q['Q']; prior=q['old']['initial']
    result=q['results']['x-QP']
    cell=int(q['cell'])
    b=['## '+i,'',f"**补测 · {LABEL[q['group']]} · {q['pool']}**　初选{KEYS[q['S']]}，复选保留{KEYS[k]}。",'',
        safe(q['a']['intent']),'',describe(q),'']
    if i in notes:b+=['**回看**　'+safe(notes[i]),'']
    b+=['<details>','<summary>制稿、两次独立复选和换位验收</summary>','']
    for z in 'MN':
        b+=['**'+KEYS[z]+'**　'+safe(q['a']['options'][z]['reason']),'',abbr(q,z),'']
    b+=bands(q)
    b+=[ballot_line('初选',q['a'])]
    b+=[ballot_line(f"复选 第{v['pass']}轮",v)for v in sorted(q['review']['c'],key=lambda a:a['pass'])]
    b+=['',f"**上轮 {q['previous']}**　初选 {prior['at']}。"+safe(prior['reason']),'']
    for t in q['tests'].values():
        token=t['ticket'] or STATUS[t['result']]
        b.append(f"- {KEYS[t['pair'][0]]}对上轮初选　{token}")
    for v in sorted(q['review']['j'],key=lambda a:(a['ticket'],a['pass'])):
        b.append(ballot_line(f"{v['ticket']} 第{v['pass']}轮",v))
    b+=['','</details>','']+operation_table(q)
    if k=='O':
        b+=['**保留原片，不导入。**','']
    else:
        info={'W':'本题对旧稿两轮胜出','L':'本题对旧稿两轮落败'}.get(result,'本题对旧稿未分胜负')
        b+=['<details>','<summary>只展开复选留用的一段参数</summary>','',
            info+'。只作复查，不套用到其他照片，未经过美图实机。','',
            '```text',paragraph(q,k),'```','','</details>','']
    b+=[f'[返回索引](../index.md) · [构思与参数](../authors/{cell:02d}.jsonl) · [分组操作](../steps/{cell:02d}.jsonl) · [区域测量](../measure/{cell:02d}.jsonl) · [旧稿](../../../selection/authors/{cell:02d}.jsonl)','']
    return b
def link(q):
    return f"[{q['id']}](cases/{int(q['cell']):02d}.md#{q['id'].lower()})"
def build(record=False):
    rows=allrows()
    notes=own_notes(rows)
    by=keyed(rows)
    index=['# 查阅 300 张同图补测','',
       '[直接比较结果](counts.md) · [固定规则](protocol.md) · [前 900 张](../index.md)','',
       'X 编号为美图补测，G 编号为上轮同一张原片。选稿之前不透露对应关系。复选稿只留一段可粘贴的文字，未胜或分歧的也原样保留用于研究。未经过手机实机。','',
       '## 事先固定的回看位置','']
    items=[]
    for (g,w),i in fixed(rows).items():
        label='修订稿' if w=='W'else'旧稿'
        if i is None:items.append([LABEL[g],label,'空缺','没有符合该结果的题'])
        else:items.append([LABEL[g],label,link(by[i]),safe(notes[i])])
    index+=md(['来源','两轮都选','题号','复看所得与退回条件'],items)
    for g in GROUPS:
        body=[]
        for q in rows:
            if q['group']!=g:continue
            hint=q['a']['intent']
            body.append([link(q),q['previous'],q['pool'],safe(hint[:38]+('…' if len(hint)>38 else '')),
                         KEYS[q['Q']],STATUS[q['results']['x-QP']]])
        assert len(body)==100
        index+=['## '+LABEL[g],'',*md(['补测','上轮','标签','画面与取舍','复选留用','复选对上轮初选'],body)]
    texts=set()
    for cell,part in zones(rows,lambda r:int(r['cell'])):
        doc=[f"# {part[0]['id']} 至 {part[-1]['id']}",'',
           '只用公开授权小样做离线近似，不代表应用回读。A、B、C 在各人原话中各指当页位置，验收对照上轮全局初选。相同的展示对只评一次。数值为八位编码值，区域为作者在原片上确定的框。','',
           '[按题号](../index.md) · [完整计数](../counts.md) · [研究协议](../protocol.md)','']
        assert len(part)==12
        for q in part:
            doc+=article(q,notes)
            for k in 'MN':texts.add(paragraph(q,k))
        text=save(ROOT/f'cases/{cell:02d}.md',doc,record)
        assert re.findall('^## (X[0-9]{3})$',text,re.M)==[q['id'] for q in part]
        assert re.findall(r'```text\n([^`]+?)\n```',text)==[paragraph(q,q['Q'])for q in part if q['Q']!='O']
    ix=save(ROOT/'index.md',index,record)
    freq=Counter(re.findall(r'\[(X\d{3})\]\(cases/',ix))
    assert freq==Counter(by.keys())+Counter(notes.keys())
    print('Cases',len(rows),'unique proposed paragraphs',len(texts),'kept',Counter(q['Q']for q in rows),
          'operation groups',sum(len(q['log'][k]['logs']) for q in rows for k in 'MN'))
if __name__=='__main__':
    assert sys.argv[1:]in [[],['--record']]
    build('--record' in sys.argv)
