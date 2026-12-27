"""Readable per-case paths to evidence. No images or network. Verify all publishable paragraphs."""
import re, hashlib, json
from html import escape
from diagnose import (ROOT, GROUPS, LABEL, collect, lines, keyed, md, preview, zones)
from collections import Counter
BASIC='亮度 对比度 曝光 高光 暗部 饱和度 色温 色调 光感 氛围 智能补光 褪色 锐化 清晰度 颗粒 色散 暗角 自然光 弱光 逆光'.split()
FIELDS=BASIC+[f'HSL-{p}-{c}色' for c in '红橙黄绿青蓝紫' for p in ('色相','饱和度','明度')]+['色调分离-高光-黄色','色调分离-阴影-蓝色']
KEYS={'M':'第一稿','N':'另一稿','O':'原片','S':'制稿初选','Q':'复选结果','P':'上轮初选','T':'难分','R':'均不留'}
KEYS.update(D='对照第一稿',E='对照另一稿',U='对照初选',B='对照复选')
STATUS={'same':'像素相同','display':'显示相同','T':'均平','R':'均弃','W':'前者胜','L':'后者胜','split':'两票分歧'}
RM={'pass':'可比','orientation':'方向不明','size':'尺寸不同','edge':'边缘差异','shift':'疑似平移','weak':'结构太弱','layout':'布局差异','missing':'缺对照','same-grid':'网格相同','same-pixels':'像素相同'}
STAMP={'portrait':'PPR10K 专家 C','scene':'FiveK 专家 C','mobile':'S24 风格 0'}
ERRATA=json.loads((ROOT/'errata.json').read_text(encoding='utf-8'))
def safe(s):
    # Ballot text is a quotation, not markup.
    assert isinstance(s,str) and '\n' not in s and '\r' not in s
    return re.sub(r'([\\*\[\]_\x60~|])',r'\\\1',escape(s,quote=False))
def fmt(v):
    return '—' if v is None else f'{v:+.1f}'.replace('-0.0','0.0').replace('+0.0','0.0')
def paragraph(q,key):
    assert key in 'MN' and len(key)==1
    params=q['params'][key]
    assert set(params)<=set(FIELDS)
    txt='\n'.join(f'{k} '+(f'{params[k]:+d}' if params.get(k) else '0') for k in FIELDS if k in BASIC or params.get(k))
    assert hashlib.sha256(txt.encode()).hexdigest()==q['ev'][key]['text']
    return txt
def abbr(q,key):
    params=q['params'][key]
    return '、'.join(f'{k} {params[k]:+d}' for k in FIELDS if params.get(k))
def position(at,order):
    if at in 'TR':return KEYS[at]
    name=order['ABC'.index(at)]
    parts=name.split('/')
    return KEYS[parts[0]]+({'strong':'强','mild':'弱'}[parts[1]] if len(parts)>1 else '')
def ballot_line(label,r):
    v=r['vote'];order=r['order']
    layout='、'.join(position('ABC'[j],order) for j in range(len(order)))
    chosen=position(v['at'],order)
    text=f"- {label}（从左至右为{layout}）选{chosen}，把握{v['conf']}。{safe(v['reason'])}"
    for z in ERRATA:
        if all(r.get(k)==z[k] for k in ('team','page','line','id')):
            assert z['quote'] in v['reason']
            text+=f"　**勘误**　{safe(z['note'])}"
    return text
def describe(q):
    results=[]
    for r in q['tests'].values():
        p=r['pair']
        results.append(KEYS[p[0]]+'与'+KEYS[p[1]]+'，'+STATUS[r['result']])
    return '。'.join(results)+'。'
def bands(q):
    lines=[]
    for key in 'MN':
        m=q['delta'][key]
        lines.append([KEYS[key],*[fmt(m[k]) for k in ('shift','focusY','guideY','guardY','guardSpread','guardColour')]])
    return md(['相对原片','全图亮度','目标','参照','保护','保护明暗距','保护色彩跨度'],lines)
def trail(q,control=False):
    names={'light':'明暗','assist':'补光','colour':'基础色彩','hsl':'分色','split':'明暗着色','finish':'细节与暗角'}
    rows=[]
    def difference(end,start,i,j):
        x,y=end[i][j],start[i][j]
        if x is None or y is None:return '—'
        return fmt(x-y)
    for key in 'MN':
        rec=q['log'][key]
        prev=rec['areas']
        final=q['ev'][key]['base']['areas']
        assert prev==q['ev']['source']
        for i,v in enumerate(rec['logs'],1):
            fields='、'.join(f'{k} {n:+d}' for k,n in v['settings'].items())
            which=('对照' if control else '')+KEYS[key]+' '+str(i)
            rows.append([which,names[v['group']],fields,
                difference(v['areas'],prev,0,0),difference(v['areas'],prev,2,0),
                difference(v['offAreas'],final,0,0),difference(v['offAreas'],final,0,1),
                difference(v['offAreas'],final,2,3)])
            prev=v['areas']
        assert prev==final
    return rows
def operation_table(q):
    body=trail(q)
    if q.get('control'):body+=trail(q['control'],True)
    return ['<details>','<summary>每组参数加了什么，最后单独撤回会怎样</summary>','',
            '加入列为本步减前一步，撤回列为最终稿只关掉该组后减去完整最终稿。前两列变化看亮度。撤回时正数为变亮、间距拉大或色彩跨度增加。对照稿用其作者自己选的区域。分组顺序用于事后复查，手机上仍是整段一次导入。','',
            *md(['稿次与步序','组','本步参数','加后目标','加后保护','撤后目标亮度','撤后目标间距','撤后保护色彩跨度'],body),
            '</details>','']
def card(q,ref):
    i=q['id'];k=q['Q']
    rkey='d' if q['wave']=='reserve' else 'c'
    jkey='k' if rkey=='d' else 'j'
    text=['## '+i,'',f"**{LABEL[q['wave']]} · {LABEL[q['group']]} · {q['pool']}**　初选{KEYS[q['S']]}，复选保留{KEYS[k]}。",'',
          safe(q['a']['intent']),'',describe(q),'']
    text+=['<details>','<summary>看方案、代价和匿名评审原话</summary>','']
    for h in 'MN':
        text.extend(['**'+KEYS[h]+'**　'+safe(q['a']['options'][h]['reason']),'',abbr(q,h),''])
        paragraph(q,h)
    text+=bands(q)
    text+=[ballot_line('初选',q['a'])]
    for key,label in [(rkey,'复选'),('e','原流程复选'),(jkey,'验收'),('s','强弱')]:
        if not q['review'].get(key):continue
        if key=='e':
            u=q['control']
            text+=['',f"**原流程对照**　初选{KEYS[u['S']]}，复选保留{KEYS[u['Q']]}。",'',safe(u['a']['intent']),'']
            for x in 'MN':
                paragraph(u,x)
                text+=['对照'+KEYS[x]+'　'+safe(u['a']['options'][x]['reason']),'',abbr(u,x),'']
            text+=[ballot_line('原流程初选',u['a'])]
        if key=='k':
            text+=['','以下验收中的第一稿和另一稿属于修订组。带有对照字样的属于原流程。','']
        for v in sorted(q['review'][key],key=lambda z:(z['ticket'],z['pass'])):
            text.append(ballot_line(label+(' '+v['ticket'] if key==jkey else '')+' 第'+str(v['pass'])+'轮',v))
    text+=['']
    content=f"参考为 {STAMP[q['group']]}，{RM[ref['status']]}。"
    if ref['status']=='pass':
        orig=ref['mae']['O']
        sel=ref['mae'][k]
        delta=[fmt(a-b) for a,b in zip(sel,orig)]
        content+='复选稿与参考的误差相对原图'+''.join(f'，{z} {d}' for z,d in zip(['亮度','红蓝差','绿偏移','色彩跨度'],delta))+'。负值表示更接近参考。'
    text+=[content,'','</details>','']
    text+=operation_table(q)
    if k=='O':
        text+=['**保留原片，不导入。**','']
    else:
        text+=['<details>','<summary>只展开复选留用的一段参数</summary>','',
           '从同一张未调色原图开始，只读入这段完整文本。该稿可能在验收中失利，不建议套在其他照片上。','',
           '```text',paragraph(q,k),'```','','</details>','']
    n=int(q['cell'])
    text+=[f'[返回索引](../index.md) · [制稿记录](../authors/{n:02d}.jsonl) · [分组操作](../steps/{n:02d}.jsonl) · [三档测量](../measure/{n:02d}.jsonl) · [参考核对](../reference/{n:02d}.jsonl)','']
    if q['control']:
        text+=[f'[对照制稿](../control/authors/{n:02d}.jsonl) · [对照操作](../control/steps/{n:02d}.jsonl) · [对照测量](../control/measure/{n:02d}.jsonl)','']
    return text

def save(path,content,record):
    text='\n'.join(content).rstrip()+'\n'
    if record and not path.exists():
        path.parent.mkdir(exist_ok=True)
        with path.open('x',encoding='utf-8') as f:f.write(text)
    assert text==path.read_text(encoding='utf-8'),path
    assert not re.search(r'[ \t]$|!\[|(?i:<script)|https?://',text,re.M)
    return text

def build(record=False):
    rows=collect()+collect(confirm=True)
    refs=keyed([r for i in range(1,51) for r in lines(f'reference/{i:02d}')])
    assert {q['id'] for q in rows}==set(refs) and len(rows)==900
    for z in ERRATA:
        events=[v for q in rows if q['id']==z['id'] for v in q['review'][z['team'][0]]
                if all(v[k]==z[k] for k in ('team','page','line','id'))]
        assert len(events)==1 and z['quote'] in events[0]['vote']['reason']
    index=['# 按题号复盘美图参数','',
       '选一个编号，点开评审原话。每张只展开最终留用的一段，美图参数从同一原片整段导入。保留原片时没有粘贴段。胜负来自小样离线盲评，没在手机上核过渲染，不能当通用配方。','',
       '新题与原片比较，同题与上轮初选比较，留出题看修订组与原流程的复选结果。下表只列这一项，其他对照和旧稿见每张的记录。保留原片同样可能在旧题中战胜上一轮。','',
       '[试验约定](protocol.md) · [首测分项](details.md) · [留出分项](confirmation-details.md) · [参数说明](../../../phone/美图参数.md)','']
    for wave in ('new','paired','reserve'):
        key={'new':'new-QO','paired':'paired-QP','reserve':'reserve-QB'}[wave]
        for group in GROUPS:
            current=[q for q in rows if q['wave']==wave and q['group']==group]
            assert len(current)==100
            content=[]
            for q in current:
                direct=f"[{q['id']}](cases/{int(q['cell']):02d}.md#{q['id'].lower()})"
                detail=q['a']['intent']
                if len(detail)>39:detail=detail[:38]+'…'
                content.append([direct,q['pool'],safe(detail),KEYS[q['Q']],STATUS[q['results'][key]]])
            index+=['## '+LABEL[wave]+' · '+LABEL[group],'',*md(['编号','来源标签','看图出发点','保留','复选与基准'],content)]
    count=0
    for cell,chunk in zones(rows,lambda r:int(r['cell'])):
        article=[f'# {chunk[0]["id"]} 至 {chunk[-1]["id"]}','',
           '离线假设响应，未用美图实机。只记录调色，不包含原片、参考图或渲染照片。验收失利和分歧保留。','',
           '下表的数字均为 8 位编码值的变化，区域列是作者标框的平均亮度。正数更亮或跨度更大。明暗距和色彩跨度只用来检查取舍，不能当作审美评分。评审引文里的 A、B、C 对应各人看到的从左至右位置。','',
           '[按类型索引](../index.md) · [术语与分母](../protocol.md) · [参考排除条件](../alignment.md)','']
        for q in chunk:
            article.extend(card(q,refs[q['id']]))
        text=save(ROOT/'cases'/f'{cell:02d}.md',article,record)
        assert re.findall('^## (M[0-9]{3})$',text,re.M)==[q['id'] for q in chunk]
        paras=re.findall(r'```text\n([^`]+?)\n```',text)
        assert paras==[paragraph(q,q['Q']) for q in chunk if q['Q']!='O']
        count+=len(paras)
    table=save(ROOT/'index.md',index,record)
    assert Counter(re.findall(r'\[(M\d{3})\]\(cases/',table))==Counter(q['id'] for q in rows)
    print('Verified cases',len(rows),'paragraph hashes',2*sum(1+bool(r['control']) for r in rows),'selected paragraphs',count,'original kept',len(rows)-count)
if __name__=='__main__':
    import sys
    assert sys.argv[1:] in [[],['--record']]
    build('--record' in sys.argv)
