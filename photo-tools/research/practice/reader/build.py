"""Create a self-contained pocket index and legible Markdown pages from the text evidence."""
from collections import defaultdict,Counter
import csv
import json
import re
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
BLIND=HERE.parent/'blind'
NEXT=HERE.parent/'relight'
RECHECK=HERE.parent/'recheck'
VERSION={'base':'练前','own':'练后','original':'原片','source':'原片','ref':'专家 C','tie':'平手'}
NEW={'U':'修订稿胜','B':'现行稿胜','split':'两轮分歧','O':'原片胜','T':'平手','same':'两稿相同'}
VOTE={'U':'修订稿','B':'现行稿','T':'平手','O':'原片','V':'精简稿'}
FOLLOW={k:v for k,v in NEW.items()if k!='U'}|{'V':'精简稿胜'}
ORD={'first':'两轮都选前者','second':'两轮都选后者','same':'像素相同','tie':'两轮同档','split':'两轮未形成同一偏好','absent':'未试'}
SCENE={'daylight':'日间','night':'夜间','indoor':'室内','sunset/sunrise':'日出日落'}
TREAT={'U':'修订','B':'现行'}

def docs(p):
    return [json.loads(s)for s in p.read_text(encoding='utf-8').splitlines()]

def tab(p):
    with p.open(encoding='utf-8')as f:
        return list(csv.DictReader(f,delimiter='\t',quoting=csv.QUOTE_NONE))

def line(s):
    return s.strip().rstrip('。')+'。'

def curve(r):
    q=r['recipe']['global']
    return values(q)

def values(q):
    pts='，'.join(f'{x:g}→{y:g}'for x,y in q['curve'])
    c=q['chroma']
    return f'曲线 {pts}。色度 ×{c:g}，RGB 偏移 {q["balance"]}。'

def retained_layers(code,impact):
    out=[]
    assert len(code['layers'])+1==len(impact)
    for i,st in enumerate(impact):
        assert i==st['n']
        params=code['layers'][i-1]if i else code['global']
        qualifiers='，'.join(f'{key} {v}'for key,v in params.items()if key not in ('curve','balance','chroma'))
        label='局部 '+str(i)if i else '全局'
        area=(qualifiers+'。')if qualifiers else ''
        out.append((label,area+values(params)+f"加入时改动 {st['changed']:,} 像素，新增 255 / 0 端点各 {st['new255']:,} / {st['new0']:,} 像素。"))
    return out

def historic(r):
    i=r['id']
    independent=r['independent']
    side=r['votes'][0]
    rule=VERSION[independent['pick']]
    title=f"{r['batch']}.{r['n']} · {i}"
    probe=r.get('probe')
    assert bool(probe)==(side=='base')
    marks=[independent['issue']]
    if r['self']=='own' and side=='base':
        marks.append('自评相反')
    if independent['pick']!=side:
        marks.append('复评改判')
    if any(all(p['ranks'][k]<min(p['ranks']['P'],p['ranks']['Q'])for p in r['panels'])for k in ['01','10']):
        marks.append('交叉胜过两稿')
    a,b=r['region']['frame']['base'],r['region']['frame']['own']
    if r['closer96']and side=='base':
        marks.append('参考更近仍落选')
    panel_names={'O':'原片','P':'练前成稿','Q':'练后成稿','00':'练前全局','11':'练后全局','01':'前曲后色','10':'后曲前色'}
    def panel(v):
        z=defaultdict(list)
        for name,rank in v['ranks'].items():
            z[rank].append(panel_names[name])
        return ' ＞ '.join('＝'.join(z[k])for k in sorted(z))+'。'+line(v['note'])
    stat=f"在原片百分比框 {independent['rect']} 内，练前到练后，暗部 P10 为 {a['p10']:.1f} → {b['p10']:.1f}，均值 {a['Y']:.1f} → {b['Y']:.1f}，亮部 P90 为 {a['p90']:.1f} → {b['p90']:.1f}。"
    sections=[
        ('评判的差异',[
            ('旧记录',f"原制稿者选{VERSION[r['self']]}。"+line(r['prior']['comment'])),
            ('再看两稿',f"选{rule}，把握{independent['conf']}。"+line(independent['why'])),
            ('固定位置',stat),
            ('多稿一轮',panel(r['panels'][0])),
            ('多稿换位',panel(r['panels'][1])),
            ('参考距离',f"96×96 网格上，练后减练前的参考亮度误差为 {r['referenceDelta96']:+.3f}。负值表示练后较接近专家 C，不能直接用来判断好坏。")])]
    for k in ('base','own'):
        details=[('当时指令',r[k]['code']),*retained_layers(r[k]['recipe'],r[k]['applied'])]
        sections.append((VERSION[k]+'稿实际参数',details))
    if probe:
        p=[('复看意见',probe['note'])]
        for j,t in enumerate(probe['points']):
            numbers=' / '.join(f"{probe['versions'][code][j]['meanY']:.1f}"for code in 'OPQC')
            p.append((t['label'],f"中心 ({t['x']}%, {t['y']}%)，原片 / 练前 / 练后 / 专家 C 的平均亮度为 {numbers}。"))
        sections.append(('对照专家 C 后的补记',p))
    return dict(id=i,key=title,kind=side,topic=r['theme'],outcome='复看选'+rule if rule!='平手'else '复看平手',
        title=independent['label'],summary=line(independent['why']),lesson=line(independent['next']),
        tags=marks,sections=sections)

def trial_name(o):
    if o.get('label')=='O':
        return '原片'
    names={'00':'手写一','11':'手写二','10':'二曲一色','01':'一曲二色'}
    return '、'.join(names[k]for k in o.get('variants',[]))or '局部'

def get_trial(r):
    opts={o['label']:o for o in r['options']}
    t=r['trial']
    if 'attempt'in t:
        opts['L']=t['attempt']
    return opts

def trial_detail(r):
    trial=r['trial']
    opts=get_trial(r)
    kept=r['final']['from']
    grade=lambda k:trial_name(opts[k])
    outcome=grade(kept) if kept!='L'else grade(trial['base'])+'加局部'
    details=[('构思',line(r['intent'])),('视觉初选',grade(r['initial']['pick'])+'。'+line(r['initial']['reason'])),
        ('局部决策',grade(trial['base'])+'为底。'+line(trial['why']))]
    if 'attempt'in trial:
        c=trial['coverage']
        share='、'.join(f'{z[1]}/{z[0]}' for z in c['windows'])
        details.append(('实际作用',f"共改变 {c['changed']:,} 个像素，三框内分别 {share}。"+('留用局部稿。'if kept=='L'else '未选这份局部稿。')))
    details.append(('锁定',outcome+'。'+line(r['final']['reason'])))
    chosen=opts[kept]
    if kept=='O':
        assert all(not step['changed'] for step in chosen['steps'])
        details.append(('全局','保留原片。台账中的恒等曲线只用于核验，没有实际改动。'))
    else:
        details.extend(retained_layers(chosen['recipe'],chosen['steps']))
    details.append(('三框', '按目标、参照、保护顺序，左上右下百分数为 '+'、'.join(str([int(round(v*100,0))for v in s])for s in r['regions'])+'。'))
    for k,o in opts.items():
        if k=='O':
            continue
        z=o['steps'][-1]
        details.append((grade(k)+(' ✓'if k==kept else ''),o['code']+f"　末步改动 {z['changed']:,} 像素，新增通道端点 255 / 0 各 {z['new255']:,} / {z['new0']:,} 像素。"))
    return details

def subject(p):
    group='手机 · ' if p['group']=='mobile'else 'FiveK · ' if p['group']=='portrait'else '综合 · '
    return group+SCENE.get(p['pool'],p['pool'])

def readings(case,votes,mode):
    voice=[]
    assert len(votes)==3 and [v['round']for v in votes]==['1','2','3']
    caution=''
    if case['same'] and case['equals']:
        caution='三格像素完全相同。原评语如描述格间差异，无法由画面支持。'
    elif case['same']:
        caution='两份处理稿像素相同。'
    elif case['equals']:
        caution=VOTE[case['equals'][0]]+'与原片像素相同，按原片计。'
    for n,v in enumerate(votes,1):
        choice=case['normalized'][n-1]
        order='A 为'+VOTE[v['left']]+'，B 为'+VOTE[mode if v['left']=='B'else 'B']
        sel='两稿同像素'if case['same'] else VOTE[choice]
        voice.append(('盲评'+str(n),(caution if n==1 else '')+sel+'，把握'+v['confidence']+'。'+line(v['reason'])+
                     '（'+order+'，原票 '+v['choice']+'）'))
    return voice

def measured(ref,case,arms,other,tags):
    """Describe paired alternatives without treating a smaller difference as the preferred outcome."""
    i=case['id']
    assert ref['id']==i
    def level(k):
        row=arms[i,k]
        z=row['final']['from']
        label=row['trial']['base'] if z=='L' else z
        return int(next(v for v in row['initial']['readings'] if v['label']==label)['percentiles'].split('/')[1])
    label=VOTE[other]
    winner=case['primary']
    if case['equals']:
        tags.append('含相同画面')
    r=ref['against']
    m=ref['movement']
    if winner in ('B',other):
        loss=other if winner=='B' else 'B'
        if level(winner)!=level(loss):
            tags.append('较亮底稿胜' if level(winner)>level(loss) else '较暗底稿胜')
        if m[winner]['maeRGB']!=m[loss]['maeRGB']:
            tags.append('改动较大稿胜' if m[winner]['maeRGB']>m[loss]['maeRGB'] else '改动较小稿胜')
        if r[winner]['maeRGB']>r[loss]['maeRGB']:
            tags.append('参考 RGB 更近仍落选')
    rgb=' / '.join(f"{m[z]['maeRGB']:.3f}" for z in ('B',other))
    light=' / '.join(f"{r[z]['maeY']:.3f}" for z in ('O','B',other))
    comp=' / '.join(f"{r[z]['maeRGB']:.3f}" for z in ('O','B',other))
    return ('两稿差异与揭晓后的参考测量',[
        ('全局底稿',f"加局部前，现行稿 / {label}的全图亮度中位数为 {level('B')} / {level(other)}。"),
        ('实际幅度',f"现行稿 / {label}与原片的逐像素 RGB 平均绝对差为 {rgb}。"),
        ('接近程度',f"原片 / 现行稿 / {label}与参考显影的逐像素亮度平均绝对差为 {light}，RGB 为 {comp}。数值较小表示更接近，不代表更好。")])

def fresh(p,arms,case,votes,ranking,multivotes,ref,locations,layouts,people,mirror,other_votes,other_positions):
    i=p['id']
    u=arms[i,'U']
    b=arms[i,'B']
    title=subject(p)
    voice=readings(case,votes,'U')
    tags=[]
    if ranking['recovered']:
        tags.append('另有较优稿')
    if ranking['betterCross']:
        tags.append('交叉优于手写')
    if 'attempt'in u['trial']:
        tags.append('保留局部'if u['final']['from']=='L'else '未留局部')
    if u['final']['from']=='O':
        tags.append('主动留原')
    if u['initial']['pixels']!=u['final']['pixels']:
        tags.append('改变初选')
    assert len(locations)==2
    checks=list(zip(*(v['TRP']for v in locations),strict=True))
    if ('X','X') in checks:
        tags.append('取样错位')
    if any(set(pair)<=set('MX') for pair in checks):
        tags.append('取样需复核')
    if all(pair==('Y','Y') for pair in checks):
        tags.append('三框一致对准')
    details=[('盲评与把握',voice),('修订流程',trial_detail(u)),('现行流程',trial_detail(b))]
    opts=get_trial(u)
    winners='、'.join(trial_name(opts[k]) for k in ranking['recovered'])
    rec='两轮均严格胜过两张锁定稿的修订端候选有'+winners+'。'if winners else '未发现同一落选稿在两轮均严格胜过两份锁定稿。'
    findings=[('落选稿',rec),('局部对底稿',ORD[ranking['localToGlobal']]+'。'),('锁稿对初选',ORD[ranking['finalToInitial']]+'。')]
    for j,(v,z) in enumerate(zip(multivotes,ranking['ranks'],strict=True),1):
        names={'baseline':'现行留稿',**{k:trial_name(o)for k,o in opts.items()}}
        by_rank=defaultdict(list)
        for k,d in z.items():
            by_rank[d].append(names[k])
        order=' ＞ '.join('＝'.join(by_rank[t]) for t in sorted(by_rank))
        assignment=layouts[i,j]
        letters={'baseline':b['final']['pixels'],**{k:o['pixels']for k,o in opts.items()}}
        key='、'.join('OABCDEF'[n]+' 为'+'和'.join(names[k]for k in names if letters[k]==px)
                       for n,px in enumerate(assignment))
        findings.append(('多稿'+str(j),order+'。'+line(v['reason'])+'（'+key+'）'))
    details.append(('独立多稿复查',findings))
    names={'U':'修订稿在前','B':'现行稿在前','split':'两次不一致','tie':'两次均同档','same':'成稿像素相同'}
    rows=[('锁稿次序','展开修订稿候选时'+names[mirror['fullU']]+'。展开现行稿候选时'+names[mirror['fullB']]+'。')]
    if set([mirror['fullU'],mirror['fullB']])=={'B','U'}:
        tags.append('换候选后反转')
    for j,(v,z)in enumerate(zip(other_votes,mirror['ranksB'],strict=True),1):
        opts_b=get_trial(b)
        items={'baseline':'修订留稿',**{k:trial_name(o)for k,o in opts_b.items()}}
        by_rank=defaultdict(list)
        for k,d in z.items():
            by_rank[d].append(items[k])
        order=' ＞ '.join('＝'.join(by_rank[t])for t in sorted(by_rank))
        letters={'baseline':u['final']['pixels'],**{k:o['pixels']for k,o in opts_b.items()}}
        key='、'.join('OABCDEF'[n]+' 为'+'和'.join(items[k]for k in items if letters[k]==px)
                       for n,px in enumerate(other_positions[i,j]))
        rows.append(('反过来'+str(j),order+'。'+line(v['reason'])+'（'+key+'）'))
    details.append(('改看现行稿的候选集合',rows))
    rubric={'Y':'对准','X':'错位','M':'混入别物','Q':'难辨'}
    spot=[]
    for j,v in enumerate(locations,1):
        label='，'.join(k+rubric[z]for k,z in zip(['目标','参照','保护'],v['TRP'],strict=True))
        spot.append(('位置核对'+str(j),label+'。'+line(v['evidence'])))
    details.append(('单看修订稿取样位置',spot))
    if people:
        tags.append('人物三处复看')
        pp=[('再看意见',people['note'])]
        for j,pt in enumerate(people['points']):
            def reading(k,field=0):
                values=people['versions']
                def unit(m):
                    value=values[m][j][field]
                    return f'{value:.1f}' if value is not None else '难分'
                base=unit(k+'g')+' → ' if k+'g' in values else ''
                return base+unit(k)
            v=' / '.join(reading(k)for k in 'OBU')
            hue=' / '.join(reading(k,1)for k in 'OBU')
            gap=' / '.join(reading(k,2)for k in 'OBU')
            other=''.join(f" 修订端落选的{trial_name(opts[k])}为 {vals[j][0]:.1f}。"for k,vals in people.get('other',{}).items())
            pp.append((pt['label'],f"中心 ({pt['x']}%, {pt['y']}%) 共 {pt['n']} 像素。原片 / 现行 / 修订的平均亮度为 {v}。"+other+
                       f" 红减蓝为 {hue}。原定亮暗组的差为 {gap}。"))
        pp.append(('读法','位置为揭底后另选，箭头为同一稿加局部前后。红减蓝帮助查偏色。难分表示原片该处无法分出亮暗两组。读数不代表肤色标准或解析力。'))
        details.append(('人物相关题的三处复看',pp))
    details.append(measured(ref,case,arms,'U',tags))
    return dict(id=i,key=i+' · '+p['sid'],kind='new',topic=title,outcome=NEW[case['primary']],
       title=line(u['intent']),summary=voice[0][1],lesson=rec,tags=tags,sections=details)

def prelocal_rows():
    root=NEXT/'global-check'
    data={(x['id'],x['mode']):x for x in json.loads((root/'cases.json').read_text(encoding='utf8'))}
    assert len(data)==360
    for v in tab(root/'votes.tsv'):
        d=data[v['id'],v['mode']]
        d.setdefault('ballots',[]).append(v)
    return data

def global_review(i,data,arms,tags):
    labels={'alternate':'两轮都选另一份全局','confirm':'两轮都支持初选','opposed':'两轮直接相反',
            'original':'两轮都选原片','edit':'原选原片，两轮都选同一份改稿','same':'显示相同',
            'tie':'两轮都平手','split':'两轮没有共识'}
    code={'O':'原片','A':'初选页 A','B':'初选页 B','T':'平手'}
    items=[('范围','只复看同一方当时的两张全局稿和原片。两次换位、换人。字母按该方初选页还原。没有重评最终成片。')]
    hits=0
    for mode,title in [('B','现行'),('V','精简')]:
        obj=data[i,mode]
        assert obj['initial']==arms[i,mode]['initial']['pick']
        if obj['tag']=='alternate':
            tags.append(title+'底稿被反选')
            hits+=1
        before=code[obj['initial']]
        items.append((title+'底稿','原选'+before+'。'+labels[obj['tag']]+'。'))
        assert [v['round']for v in obj['ballots']]==['1','2']
        for j,r in enumerate(obj['ballots']):
            left=r['left']
            pos='左为'+left+'，右为'+('A'if left=='B'else 'B')
            assert r['choice']==obj['shown'][j]
            text=code[obj['picks'][j]]+'，把握'+r['confidence']+'。'+r['reason']
            items.append((title+'复看'+str(j+1),text+'（'+pos+'，原票 '+r['choice']+'）'))
    if hits:
        tags.append('至少一份底稿被反选')
    return ('另看两套底稿',items)

def follow(p,arms,case,votes,ref,scene,prelocal,spots):
    i=p['id']
    v,b=arms[i,'V'],arms[i,'B']
    voice=readings(case,votes,'V')
    tags=[]
    if 'attempt'in v['trial']:
        tags.append('保留局部'if v['final']['from']=='L'else '未留局部')
    if v['final']['from']=='O':
        tags.append('主动留原')
    if v['initial']['pixels']!=v['final']['pixels']:
        tags.append('改变初选')
    def base(r):
        key=r['trial']['base']if r['final']['from']=='L'else r['final']['from']
        a=next(q for q in r['initial']['readings']if q['label']==key)
        return key,a['percentiles']
    def level(r):
        k,s=base(r)
        return s+'。'+('终选全局与初选一致。'if k==r['initial']['pick']else '终选改了全局。')
    if base(v)[0]!=v['initial']['pick']:
        tags.append('更换全局')
    if set(case['normalized'][:2])=={'V','B'} and not case['same']:
        tags.append('两轮直接反向')
    check=[('现行',level(b)),('精简',level(v)),('说明','以终选所用的全局稿为准。原片也可以入选。三个数分别为全图第 5、50、95 百分位亮度。已扣除后续局部层，不能从这里推断哪份更美。')]
    details=[('盲评与把握',voice),('精简流程',trial_detail(v)),('现行流程',trial_detail(b)),('加局部之前',check)]
    details.append(global_review(i,prelocal,arms,tags))
    if i in spots:
        tags.append('三处补测')
        spot=spots[i]
        values=spot['versions']
        info=[('范围','揭晓后选取的三个位置。前两项为中心百分比。显示亮度均值从原片到各自底稿和终稿，未留局部时只写一个值。')]
        for j,z in enumerate(spot['points']):
            def sample(k):
                return f'{values[k][j][0]:.1f}'
            def stage(k):
                return (sample(k+'g')+' → 'if k+'g'in values else '')+sample(k)
            info.append((z['label'],f"{z['x']}%, {z['y']}%。原片 {sample('O')}，现行 {stage('B')}，精简 {stage('V')}。"))
        info.append(('下次看',spot['note']))
        details.append(('三处亮度补测',info))
    details.append(measured(ref,case,arms,'V',tags))
    return dict(id=i,key=i+' · '+p['sid'],kind='follow',topic=subject(p),outcome=FOLLOW[case['primary']],
        visible=scene['visible'],title=scene['visible']+' · 揭晓后复看　'+scene['question'],
        summary=voice[0][1],lesson=voice[1][1],tags=tags,sections=details)

def groups(p):
    v=defaultdict(list)
    for q in tab(p):
        v[q['id']].append(q)
    return v

def collect(first_only=False):
    old=[]
    for f in sorted((RECHECK/'records').glob('*.jsonl')):
        if f.stem!='uncertain':
            old.extend(historic(v)for v in docs(f))
    assert Counter(r['kind']for r in old)=={'base':179,'own':130}
    old.sort(key=lambda r:r['kind'])
    votes=groups(BLIND/'choices.tsv')
    mvotes=groups(BLIND/'selection.tsv')
    locations=groups(BLIND/'windows.tsv')
    people={r['id']:r for r in docs(BLIND/'people.jsonl')}
    for row in docs(BLIND/'people-alternates.jsonl'):
        people[row['id']]['other']=row['other']
    mirror={r['id']:r for r in docs(BLIND/'mirror-cases.jsonl')}
    other_votes=groups(BLIND/'mirror.tsv')
    records=[{c['id']:c for c in docs(BLIND/p)}for p in ['cases.jsonl','selection-cases.jsonl','reference.jsonl']]
    arms={(r['id'],r['mode']):r for f in (BLIND/'entries').glob('*.jsonl')for r in docs(f)}
    sys.path.insert(0,str(BLIND))
    from selection import layout
    from mirror import positions
    layouts={(q['id'],q['phase']):q['order']for q in layout(arms)}
    other_positions={(q['id'],q['phase']):q['order']for q in positions(arms)}
    new=[]
    for p in tab(BLIND/'inputs.tsv'):
        i=p['id']
        new.append(fresh(p,arms,records[0][i],votes[i],records[1][i],mvotes[i],records[2][i],locations[i],
                         layouts,people.get(i),mirror[i],other_votes[i],other_positions))
    assert len(new)==300 and len({r['id']for r in new+old})==609
    if first_only or not (NEXT/'choices.tsv').exists():
        return old+new
    ballots=groups(NEXT/'choices.tsv')
    records={c['id']:c for c in docs(NEXT/'cases.jsonl')}
    arms={(r['id'],r['mode']):r for f in (NEXT/'entries').glob('*.jsonl')for r in docs(f)}
    refs={c['id']:c for c in docs(NEXT/'reference.jsonl')}
    prelocal=prelocal_rows()
    spots={r['id']:r for r in docs(NEXT/'spots.jsonl')}
    scenes=tab(NEXT/'scene-checks.tsv')
    assert [q['id']for q in scenes]==[f'R{i:03}' for i in range(1,181)]
    assert len({q['question']for q in scenes})==len({q['visible']for q in scenes})==len(scenes)
    second=[]
    for p,q in zip(tab(NEXT/'inputs.tsv'),scenes,strict=True):
        i=p['id']
        assert i==q['id'] and q['visible'].strip() and q['question'].endswith('？')
        second.append(follow(p,arms,records[i],ballots[i],refs[i],q,prelocal,spots))
    assert len(second)==180 and len({r['id']for r in old+new+second})==789
    cases=old+new+second
    study=HERE.parent/'selection'
    if (study/'secondary.json').exists():
        sys.path.insert(0,str(study))
        import cards
        current=cards.build()
        assert len({r['id']for r in cases+current})==1389
        cases.extend(current)
    return cases

def render(rows):
    values=json.dumps(rows,ensure_ascii=False,separators=(',',':'))
    safe=values.replace('<','\\u003c').replace('>','\\u003e').replace('&','\\u0026')
    page=(HERE/'template.html').read_text(encoding='utf-8')
    code=(HERE/'reader.js').read_text(encoding='utf-8')
    return page.replace('%%JS%%',code).replace('%%JSON%%',safe)

def markdown(rows,later=False):
    root,step,keys=(NEXT,18,FOLLOW) if later else (BLIND,30,NEW)
    labels={k:sum(x['outcome']==v for x in rows)for k,v in keys.items()}
    assert len(rows)==step*10
    report=json.loads((root/'report.json').read_text(encoding='utf-8'))['primary']
    assert all(report[k]==n for k,n in labels.items())
    intro=['# 新盲测逐张索引',
        '[结论](README.md) · [盲测规则](protocol.md) · [识别漏选](selection.md) · [取样定位](windows.md) · [参数表说明](method.md) · [离线检索页](../reader/选稿复盘.html)',
        '现行和修订两份稿均由独立会话处理同一份原片。主结果只看前两次，第三次单列。额外两种多稿复查只查选稿和展示方式。原片仍可能比任何试稿更好。',
        '| 编号 | 题材标签 | 两轮结论 | 另有较优稿 |','|---|---|---|---|']
    if later:
        intro=['# 独立追测逐张索引',
            '[结论](README.md) · [判定规则](protocol.md) · [过程说明](measurement.md) · [参数说明](../blind/method.md) · [离线检索页](../reader/选稿复盘.html)',
            '精简稿与现行稿在相同的候选上限下独立制稿。下表只记录这批 180 张的前两轮结果。点击编号可看完整过程，表中“更换全局”比较精简说明下的初选与终选所用全局底稿。',
            '[另看两套底稿](global-check/README.md)核对初选，不重算成片分数。[三处亮度补测](contrasts.md)只用于个案。',
            '抽样标签可能和实际内容不符。画面与[逐图问题](scene-checks.tsv)是投票揭晓后根据缩图补写的复看提示。保留初始分组、参数和全部原票。',
            '| 编号 | 画面 | 抽样标签 | 两轮结论 | 更换全局 |','|---|---|---|---|---|']
    flag='更换全局'if later else '另有较优稿'
    method='../../blind/method.md' if later else '../method.md'
    for c in range(1,11):
        subset=rows[(c-1)*step:c*step]
        ref=f'{c:02}'
        assert all(int(r['id'][1:])==(c-1)*step+j for j,r in enumerate(subset,1))
        doc=[f'# 新题 {subset[0]["id"]} 至 {subset[-1]["id"]}',
             f'[全部编号](../index.md) · [步骤与显示字母]({method}) · [这组完整参数](../entries/{ref}.jsonl)',
             '✓ 表示最终选中的具体指令。每轮显示顺序独立打乱，原评语中的左右与字母仅对应当时页面。两稿相同时以同一像素为准。题材来自抽样标签。']
        for row in subset:
            i=row['id']
            yes='有' if flag in row['tags']else '—'
            visible=row['visible']+' | ' if later else ''
            intro.append(f"| [{i}](reviews/{ref}.md#{i.lower()}) | {visible}{row['topic']} | {row['outcome']} | {yes} |")
            doc.extend(['## '+i,'**'+row['topic']+'　'+row['outcome']+'**　'+row['key'].split(' · ')[-1],
                        row['title']])
            if not later:
                doc.append(row['lesson'])
            for label,values in row['sections']:
                payload='\n'.join('- **'+k+'**　'+s for k,s in values)
                if label=='盲评与把握':
                    doc.append(payload)
                else:
                    doc.append('<details><summary>'+label+'</summary>\n\n'+payload+'\n\n</details>')
        yield root/'reviews'/(ref+'.md'),'\n\n'.join(doc)+'\n'
    yield root/'index.md','\n\n'.join(intro[:3])+'\n\n'+'\n'.join(intro[3:])+'\n'

def main():
    data=collect()
    paths=[(HERE/'选稿复盘.html',render(data)),*markdown([r for r in data if r['kind']=='new'])]
    if len(data)>609:
        paths.extend(markdown([r for r in data if r['kind']=='follow'],True))
    if any(r['kind']=='global'for r in data):
        import cards
        paths.extend(cards.markdown([r for r in data if r['kind']=='global']))
    for target,s in paths:
        if '--check'in sys.argv:
            assert target.read_bytes()==s.encode('utf8'),target
        else:
            target.parent.mkdir(exist_ok=True)
            target.write_text(s,encoding='utf8')
    print(f'Checked {len(data)} cards and {len(paths)-1} generated Markdown files.')

if __name__=='__main__':
    main()
