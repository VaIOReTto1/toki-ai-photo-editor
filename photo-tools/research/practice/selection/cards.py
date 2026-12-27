"""ONE research card per photograph, with labels restored and no photos embedded."""
from html import escape
from pathlib import Path

HERE=Path(__file__).resolve().parent
POOLS={'PPR10K':'人像','indoor':'手机室内','night':'手机夜间','daylight':'手机日间','sunset/sunrise':'手机日出日落'}
STATUS={'W':'改选胜','L':'初选胜','T':'同票平手','R':'同票退回','split':'未一致','same':'同幅','display':'展示相同'}
ALTS={'H':'自己回看','D':'双人复选'}
ROLES={'target':'目标','reference':'参照','protect':'保护'}

def note(v):
    return str(v).strip().rstrip('。')+'。'

def display(x):
    return '缺失'if x is None else f'{x:g}'

def values(g):
    cols='，'.join(f'{x:g}→{y:g}'for x,y in g['curve'])
    return f'曲线 {cols}。色度 ×{g["chroma"]:g}，RGB 偏移 {g["balance"]}。'

def changes(q):
    count=q['changed']
    return f"变动 {count} 像素（{q['percent']:g}%），变化处平均明度差 {q['avgYOnChanged']:+g}。新增通道触顶像素 {q['newMaxPixels']}，触底 {q['newMinPixels']}。"

def order(v,phase):
    pairs='AB'if phase=='pair'else 'OAB'if phase=='first'else 'XYZ'
    key='、'.join(a+'→'+b for a,b in zip(pairs,v['order']))
    orig=v['at']
    shown=orig.translate(str.maketrans(pairs,v['order']))
    if orig=='T':shown='无唯一首选'if phase=='triple'else '平手'
    if orig=='R':shown='两幅都退'
    return f"{key}。{orig}（{shown}，{v['conf']}把握）。"+note(v['reason'])

def pick_title(q):
    return '，'.join(['首选 '+q['P'],'回看后 '+q['H'],'复选后 '+q['D']])+'。'

def rowtable(db):
    indexed={}
    for r in db['rows']:
        indexed[r['id'],r['stage'],r['mode']]=r
    return indexed

def outcome(x):
    return STATUS[x['outcome']]

def summary(records):
    return '，'.join(ALTS[k]+outcome(records[k])for k in 'HD')+'。'

def get_vote(db,record):
    ticket=record['ticket']
    if not ticket:return []
    return [db['votes'][ticket,n]for n in (1,2)]

def border(r):
    if not r or not r['affected']:
        return [],None
    n=r['affected']
    diff=r['after']-r['before']
    tags=['白片边界'+('拉开'if diff>0 else '收拢'if diff<0 else '平均不变')]
    if r['fixedCoreDarkerNeighbor']:tags.append('白片内点不变外点变暗')
    text=(f"原输入连续纯白小片，共 {n} 条边的内点或外点发生明度变化。"
          f"平均内减外从 {r['before']/10000/n:.3f} 到 {r['after']/10000/n:.3f}。"
          f"其中 {r['fixedCoreDarkerNeighbor']} 条内点明度不动、外点变暗。仅作定位。")
    return tags,text

def prepare(db,m,rows,i):
    a=db['authors'][i]
    d=db['data'][i]
    c=db['choices'][i]
    base={k:rows[i,'base',k]for k in 'HD'}
    final={k:rows[i,'final',k]for k in 'HD'}
    rel='同一底稿'if c['P']==c['H']==c['D']else '共同改选'if c['H']==c['D']else '三种各异'if len(set(c[k]for k in 'PHD'))==3 else '回看改选'if c['P']!=c['H']else '复选改选'
    tags=[]
    if c['P']=='O':tags.append('首选原片')
    for mode,n in [('H','回看'),('D','复选')]:
        if c[mode]!=c['P']:
            tags.append(n+('改回原片'if c[mode]=='O'else '放弃原片'if c['P']=='O'else '两稿换选'))
            changed=m['observations'][c[mode]]['all']['range'][1]-m['observations'][c['P']]['all']['range'][1]
            tags.append(n+('选亮'if changed>0 else '选暗'if changed<0 else '中位未变'))
        if base[mode]['ticket'] and final[mode]['ticket']:
            unchanged=all(db['finals'][i,k][0]==a['options'][k]['pixels']for k in (c['P'],c[mode]))
            b0,b1=(q[mode]['outcome']for q in (base,final))
            if unchanged and b0!=b1:tags.append(n+'两稿均未改但判定变了')
            if {b0,b1}=={'W','L'}:tags.append(n+('同图胜负反转' if unchanged else '局部后胜负反转'))
        for label,r in [('底稿',base[mode]),('成片',final[mode])]:
            if r['ticket']:tags.append(n+label+outcome(r))
    if '低'in [a['initial']['conf'],a['self']['conf']]:tags.append('有低把握')
    if a['self']['at']=='T':tags.append('回看难分')
    choose=db['choose'][i]
    v=['T'if q['at']=='T'else q['order']['XYZ'.index(q['at'])]for q in choose]
    if v[0]!=v[1]or 'T'in v:tags.append('复选未达成')
    params=[('方向顺序',f"第一份对应 {a['first'][0]}，第二份对应 {a['first'][1]}。O 是原片。参数使用研究缩图的 RGB 码值。")]
    for name in 'AB':
        entry=a['options'][name]
        params.append((name+' 的指令',entry['code']))
        params.append((name+' 的全局',values(entry['recipe']['global'])+changes(entry['steps'][0]['impact'])))
    judgments=[('最初判断',order(a['initial'],'first')),('换位回看',order(a['self'],'triple'))]
    judgments.extend((f'独立复选 {p}',order(v,'triple'))for p,v in enumerate(choose,1))
    judgments.append(('规则',pick_title(c)+'回看有唯一首选才改。双人须一致且非平手才改。不同票先保留初选。展示重复时两法均留初选。'))
    meters=[('研究输入',f"{a['width']}×{a['height']} 像素。画面统一按缓存方向展示，不能由小样判断原大纹理。"),
            ('全幅', '，'.join(k+' '+ '/'.join(map(str,m['observations'][k]['all']['range']))for k in 'OAB')+'。为全图 5%、50%、95% 位置的明度。框是作者目测估计，不能代替语义识别。')]
    for rect,(k,label)in zip(a['regions'],ROLES.items()):
        z=[m['observations'][v][k]for v in 'OAB']
        bits=[]
        for key,title in [('Y','平均明度'),('gap','原明暗间距'),('span','色度跨度')]:
            bits.append(title+' '+ ' / '.join(display(s[key])for s in z))
        meters.append((label+'区',f"{rect}% · {m['counts'][k]} 像素。O / A / B 依次为"+'，'.join(bits)+'。'))
    local=[]
    for k in 'OAB':
        q=db['local'].get((i,k))
        if q is None:continue
        operation='未试'if q['code']=='-' else ('保留'if q['pick']=='L'else'撤回')
        tags.append('局部'+operation)
        local.append((k+' 的判断',note(q['reason'])))
        if q['code']!='-':
            lay=q['attempt']['recipe']['layers'][0]
            where='，'.join(str(s)+' '+str(v)for s,v in lay.items()if s not in ('curve','balance','chroma'))
            local.append((k+' 的局部',q['code']+'。'+where+'。'+values(lay)+changes(q['attempt']['steps'][1]['impact'])+
                         ('实际变化重心 '+str(q['changes']['centerPercent'])+'%。'if q['changes']['changed'] else '没有发生像素变化。')))
            mark,b=border(db['rims'][i,k])
            tags.extend(mark)
            if b:local.append((k+' 的亮面边界',b))
        local.append((k+' '+operation,note(q['note'])))
    sections=[('构思与两份试稿',params),('初选、换位和独立复选',judgments),('同位置的光色',meters),('锁定底稿后的局部判断',local)]
    for title,subset in [('底稿',base),('成片',final)]:
        review=[]
        seen=set()
        for k,r in subset.items():
            title2=ALTS[k]+' '+r['selected']+' 与初选 '+c['P']
            if not r['ticket']:
                review.append((title2,outcome(r)+'，没有出题。'))
                continue
            if r['ticket']in seen:
                review.append((title2,'与上一对共用两票。'+outcome(r)+'。'))
                continue
            seen.add(r['ticket'])
            review.append((title2,outcome(r)+'。下列左 A、右 B 逐轮对应不同的稿名。'))
            for j,l in enumerate(get_vote(db,r),1):
                review.append((f'验收 {j}',order(l,'pair')))
        sections.append((title+'的独立两轮验收',review))
    sections.append(('另看三幅如何排序',[(f'排序 {n}',order(t,'rank'))for n,t in enumerate(db['rank'][i],1)]))
    from describe import anchor,ranking
    comparisons=anchor([ranking(t)for t in db['rank'][i]],c)
    if comparisons['bothBelow']:tags.append('两稿都落后原片')
    for m,label in [('P','初选'),('H','回看'),('D','复选')]:
        info=comparisons[m]
        if info['result']=='W':tags.append(label+'领先原片')
        if info['result']=='L':tags.append(label+'落后原片')
        if info['miss']:tags.append(label+'错过优于原片的稿')
        if info['avoidable']:tags.append(label+'选差且另有更好')
    return dict(id=i,kind='global',key=i+' · '+d['sid'],topic=POOLS.get(d['pool'],d['pool']),title=note(a['intent']),
                outcome=rel,summary=pick_title(c)+'底稿验收中'+summary(base),lesson=summary(final),
                tags=list(dict.fromkeys(tags)),sections=sections)

def records(db,obs):
    rows=rowtable(db)
    return [prepare(db,obs[i],rows,i)for i in db['data']]


def markdown(cards):
    header=['# 全局底稿试验逐张索引',
        '[结论](README.md) · [方案](protocol.md) · [参数](parameters.md) · [辅助分析口径](secondary.md) · [离线复盘](../reader/选稿复盘.html#global)',
        'O 表示原片，A、B 表示两份全局试稿。表内三个选项从左到右为初选、回看后、复选后。每一行的两项验收分别相对同一张图的初选。点击编号展开画面目的、三处读数、每步命令、留撤缘由和验收票。',
        '| 照片 | 抽样分组 | 三种选择 | 底稿验收 | 成片验收 |','| --- | --- | --- | --- | --- |']
    for group in range(25):
        ref=f'{group+1:02d}'
        start=group*24
        subset=cards[start:start+24]
        doc=[f'# 全局底稿试验 · 第 {group+1} 组',
            '[回到 600 题](../index.md) · [研究方法](../protocol.md) · [参数含义](../parameters.md)',
            '先读画面本身，再看两种改选是否有益。独立复选参与选稿，独立验收评价结果。理由按当时位置记录，每次位置都要重新对照。不同 AI 会话不代表独立的人类评审。']
        assert len(subset)==24
        for j,r in enumerate(subset):
            ident=r['id']
            assert ident==f'G{start+j+1:03d}'
            first,end=r['summary'].split('。底稿验收中')
            header.append(f"| [{ident}](reviews/{ref}.md#{ident.lower()}) | {r['topic']} | {first} | {end} | {r['lesson']} |")
            doc.extend(['## '+ident,'**'+r['topic']+'　'+r['outcome']+'**　'+r['key'].split(' · ')[-1],escape(r['title']),
                        r['summary']+'成片验收中'+r['lesson']])
            for title,pairs in r['sections']:
                payload='\n'.join('- **'+escape(k)+'**　'+escape(text)for k,text in pairs)
                doc.append('<details><summary>'+escape(title)+'</summary>\n\n'+payload+'\n\n</details>')
        yield HERE/'reviews'/(ref+'.md'),'\n\n'.join(doc)+'\n'
    yield HERE/'index.md','\n\n'.join(header[:3])+'\n\n'+'\n'.join(header[3:])+'\n'

def build():
    import verify
    import describe
    db=verify.load()
    db['rims']=verify.unique(verify.lines('rims'),lambda q:(q['id'],q['base']))
    assert set(db['rims'])=={k for k,v in db['local'].items()if 'attempt'in v}
    obs=describe.check_observations(db)
    report=records(db,obs)
    assert len(report)==600 and len({r['id']for r in report})==600
    assert all(len(r['sections'])==7 for r in report)
    return report

def main():
    import sys
    cards=build()
    for path,content in markdown(cards):
        if '--check'in sys.argv:
            assert path.read_text(encoding='utf8')==content,path
        else:
            path.parent.mkdir(exist_ok=True)
            path.write_text(content,encoding='utf8')
    print('Checked',len(cards),'individual case reports in 25 groups')

if __name__=='__main__':main()
