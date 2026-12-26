"""Per-photo records for the local darkroom. Never edits, transmits or approves an image on its own."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile
import time
from PIL import Image
import evidence
import steps

ROOT = Path(os.environ.get('TOKI_ROLLS') or Path(__file__).resolve().parents[1] / '.local' / 'rolls').resolve()
PLAN = 'photo-plan.json'
FIELDS = ('原片优点与现场光', '具体问题与保护区域', '本张方向与回退条件',
          '实际工具和全局参数', '主体与蒙版边界检查', '局部参数与开关对比或不调理由',
          '构图取舍', '最终选择与代价')
VISION = 'vision.json'
HISTORY = 'directions.json'
GOALS = ('第一眼与情绪', '本图的光色与空间关系', '必须保留的特征与失败信号')
ROUNDS = ('手机整图换序选稿与代价', '视线、构图、光色与空间', '原尺寸肤色、纹理与局部边界',
          '重开成片与网页对照，核验画质', '对照修前构思逐项验收')

def fingerprint(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False).encode()).hexdigest()

def three(items):
    require(items and len(items)==3 and all(isinstance(x,str) and x.strip() for x in items)
            and len(set(x.strip() for x in items))==3, '请分别写明视线与情绪、光色层次、保护细节三项')
    return {k:v.strip() for k,v in zip(GOALS,items)}


def require(test, msg):
    if not test:
        raise ValueError(msg)

def digest(p):
    with p.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()

def file(d, name):
    p = d / name
    require(p.parent == d and p.name == name and not p.is_symlink() and p.is_file(), '仅可读取本张目录内的普通文件')
    return p

def image_info(p):
    with Image.open(p) as im:
        im.load()
        size = im.size
        if im.getexif().get(274, 1) in (5, 6, 7, 8):
            size = size[::-1]
        return dict(pixels=list(size), mode=im.mode, profile=evidence.profile_kind(im), embedded_icc=bool(im.info.get('icc_profile')),
                    bytes=p.stat().st_size, sha=digest(p))

def save(path, data, expires):
    require(time.time() < expires, '原图已过期')
    with tempfile.NamedTemporaryFile(dir=path.parent, mode='w', encoding='utf-8', delete=False) as tmp:
        json.dump(data, tmp, ensure_ascii=False, indent=2)
    temp = Path(tmp.name)
    try:
        require(time.time() < expires, '原图已过期')
        temp.replace(path)
    finally:
        temp.unlink(missing_ok=True)

def read(d, name):
    return json.loads(file(d, name).read_text(encoding='utf-8'))

def reading(plan):
    # These observations must exist before the first proof. Keep them together
    # with the goals, separate from decisions made while editing.
    notes = {k:plan['decisions'].get(k) for k in FIELDS[:2]}
    require(all(isinstance(v,str) and v.strip() for v in notes.values()),
            '请先看本张原片，在 photo-plan.json 记录原片优点与现场光、具体问题与保护区域')
    require(len({"".join(v.split()) for v in notes.values()})==2,'请分别描述现场光与需要处理或保护的细节')
    return notes

def analysis_marker(d, notes, identity):
    # Compare only exact, whitespace-normalized fingerprints inside this live
    # hour. Never open another photo or use the previous diagnosis as a hint.
    tag = fingerprint(["".join(v.split()) for v in notes.values()])
    label = 'reading-'+tag+'.json'
    for other in d.parent.glob('*/'+label):
        if other.parent==d or other.parent.is_symlink() or other.is_symlink():
            continue
        try:
            stamp=read(other.parent,label)
        except FileNotFoundError:
            continue  # expired during cleanup
        require(stamp['expires']<=time.time() or stamp['source']==identity['sha'],
                '本批另一张照片已使用完全相同的原片分析。请重新看图，找出本张的实际关系。')
    return d/label

QUESTIONS = ('选择与代价', '关掉局部后或另一方向的得失', '原尺寸过渡、细纹和偏色风险',
             '网页与原幅是否一致及显示风险', '原片最强的保留理由及为何仍选成片')


def challenge(plan):
    trial = plan.get('trial') or {}
    require(trial.get('mode') in ('direct','fork') and isinstance(trial.get('counter'),str)
            and trial['counter'].strip(), '请说明原图保留理由或竞争方向，并选择 direct 或 fork')
    evidence.validate(trial.get('regions'))
    return trial


def check_regions(original, size, regions):
    evidence.zone_boxes(size, regions, '原图')
    with original.open('rb') as src:
        result = subprocess.run(['node', Path(__file__).with_name('pair.cjs'), '--sizes'],
                                stdin=src, capture_output=True, text=True)
    require(result.returncode == 0, '无法核对网页预览尺寸，请检查原图和 Sharp 安装')
    displayed, *previews = json.loads(result.stdout)
    require(displayed == size, '请核对原片显示尺寸和方向')
    for pixels in previews:
        evidence.zone_boxes(pixels, regions, '网页预览')


def recall(intent):
    return json.dumps({'原片观察':intent['reading'],'修前预期':intent['goals'],'反方与取样':intent['trial'],
                       '改判记录':intent.get('history',[])},ensure_ascii=False)

def directions(d, intent, vision):
    if not (d/HISTORY).exists():
        return None
    updates=read(d,HISTORY)
    require(updates and isinstance(updates,list),'改判记录为空')
    start=intent['at']
    goals=intent['goals']
    for change in updates:
        log=read(d,change['log'])
        require(log['vision']==vision and fingerprint(log)==change['rejection']
                and log['rounds'][-1]['decision']=='return' and change['why'].strip()
                and start<change['at'] and change['before']==goals
                and three(list(change['after'].values()))==change['after']!=goals,
                '改判与退回依据不符')
        goals,start=change['after'],change['at']
    intent.update(history=updates,goals=goals,at=start)
    return digest(file(d,HISTORY))

def check_focus(d,sheet,key,seen,result,baseline):
    """An optional second look at two predeclared finalists, still part of round one."""
    detail=key['focus']
    second=seen.get('second')
    require(isinstance(second,dict) and seen.get('agrees') is True,
            '入围稿复看未一致，保留两次意见，退回重看')
    first=read(d,sheet+'.first.json')
    require(first=={k:v for k,v in seen.items() if k not in ('second','agrees')}
            and first['manifest']==digest(file(d,sheet+'.json')), '初选或换序记录已变化')
    order=detail['order']
    require(len(order)==len(set(order))==3 and 'original'in order
            and [n for n in order if n!='original']==[n for n in seen['leftToRight']
                if n!='original' and n in order][::-1]
            and detail['sha']==digest(file(d,sheet+'.focus.png')),
            '入围稿文件或换序不符')
    pick=second.get('pick')
    require(type(pick)is int and 1<=pick<=3 and second['leftToRight']==order
            and second['firstLook'].strip() and second['selected']==seen.get('selected')
            and isinstance(second['selected'],dict) and second['selected']['hash']==result
            and order[pick-1]==second['selected']['name'],
            '两次首选指向不同稿件，请退回重看')
    if len(key['key'])==5 or 'baselines' in detail:
        pairs=detail.get('baselines')
        require(len(key['key'])==5 and isinstance(pairs,dict) and set(pairs)==set(order)-{'original'}
                and set(pairs.values())==set(seen['leftToRight'])-set(order)
                and pairs.get(order[pick-1])==baseline,
                '请按初选前的配对，填写入围稿对应的底稿')

def verify_finalist_bases(focus, proofs):
    """An unselected finalist must have been eligible too. External journals need a visual check."""
    for name in focus['order']:
        record=proofs.get(name,{})
        journal=record.get('external',{})
        if journal.get('workflow')=='phone-v1':
            if journal['phase']=='global':
                require('baselines' not in focus,'两组底稿应对应两份局部稿')
            else:
                b=journal['steps'][-2]['parameters']['basis']
                base=b['base']
                if 'baselines' in focus:
                    require(focus['baselines'].get(name)==base,'入围局部稿所用底稿配对有误')
                if base!='original':
                    prior=proofs.get(base,{}).get('external',{})
                    require(prior.get('workflow')=='phone-v1' and prior.get('phase')=='global'
                            and prior.get('result')==b['baseHash'],'两份入围稿都须有对应的手机全局底稿')
            continue
        recipe=record.get('recipe')
        if not recipe:
            continue
        if 'baselines' in focus:
            choices=[focus['baselines'][name]]
            require(recipe['layers'] and recipe['global'], '两组底稿应对应两份局部稿')
        elif recipe['layers'] and recipe['global']:
            choices=list(proofs)
        else:
            continue
        bases=[proofs.get(k,{}).get('recipe') for k in choices]
        require(any(b and not b['layers'] and b['global']==recipe['global'] for b in bases),
                '两份入围稿都须有对应的全局底稿')

def check_display(d, sheet, key, seen, fork):
    """Re-read the shown tiles. Preserve past manifests created before tile receipts."""
    if 'display' not in key and not any('view' in item for item in key['key']):
        return
    require(key.get('display')=='rgb-v1','展示像素记录不完整')
    views={item['name']:item.get('view') for item in key['key']}
    def check_page(name, choice, order):
        require(choice.get('leftToRight')==order, '换序位置与实际展示不符')
        checks=[]
        with Image.open(file(d,name)) as img:
            x=0
            for label in order:
                v=views.get(label)
                require(isinstance(v,dict),'缺少展示像素记录')
                w,h=v.get('width'),v.get('height')
                require(type(w)is int and type(h)is int and 0<w<=470 and 0<h<=535 and
                        x+w<=img.width and h<=img.height,'展示分块尺寸不符')
                raw=img.crop((x,0,x+w,h)).convert('RGB').tobytes()
                checks.append((w,h,hashlib.sha256(raw).hexdigest()))
                require(checks[-1][2]==v.get('rgb'),'展示像素与记录不符')
                x+=w+6
            require(img.size==(x-6,max(a[1]for a in checks)),'对照图尺寸记录不符')
        same=[[i+1,j+1] for i,t in enumerate(checks) for j,b in enumerate(checks) if i<j and t==b]
        require(choice.get('equalTiles',[])==same,'相同画面的标记与展示不符')
        require(not any(choice.get('pick') in pair for pair in same),
                '首选与另一位置展示像素完全相同，保留意见，核实原尺寸后重新选稿')
        if fork:
            require(len(set(checks))>=3,'展示中不足两个可区分的试稿')
    check_page(sheet,seen,[r['name'] for r in key['key']])
    if 'focus' in key:
        check_page(sheet+'.focus.png',seen['second'],key['focus']['order'])

def comparison(d, sheet, source, result, since, plan, direction):
    require(sheet and sheet.startswith('compare-') and sheet.endswith('.png'), '一审需提供本稿的换序对照图')
    key = read(d, sheet+'.json')
    seen = read(d, sheet+'.review.json')
    require('purpose' not in key and 'purpose' not in seen, '局部前试选不计入一审，请另看实际成片')
    require(file(d, sheet).stat().st_mtime_ns >= since and digest(file(d,sheet))==key['sha']
            and seen['firstLook'].strip() and seen['leftToRight']==[x['name'] for x in key['key']], '对照记录无效')
    candidates = {x['name']: x['hash'] for x in key['key']}
    require(candidates.get('original')==source and result in candidates.values()
            and len(set(candidates.values())-{source})>=1, '需要原片、针对本图的试稿和所选成片')
    pick=seen.get('pick')
    require(type(pick) is int and 1<=pick<=len(key['key']) and
            key['key'][pick-1]['hash']==result and result!=source,
            '所选成片不是揭晓前首选，原图胜出或平手请暂缓交付')
    require(len(candidates)==len(key['key'])==len(set(candidates.values())), '候选重复')
    if 'focus' in key:
        check_focus(d,sheet,key,seen,result,plan.get('baseline'))
    else:
        require('second' not in seen and not (d/(sheet+'.first.json')).exists()
                and not (d/(sheet+'.focus.png')).exists(),'缺少入围稿复看记录')
    if plan['trial']['mode']=='fork':
        require(len(candidates)>=3,'有方向分歧，须加入不同思路的第二份候选')
    check_display(d,sheet,key,seen,plan['trial']['mode']=='fork')
    baseline=plan.get('baseline')
    require(baseline=='none' or (baseline in candidates and candidates[baseline]!=result),
            '有局部处理须加入关闭局部的整体稿，未用局部填 none')
    proofs={}
    for name,sha in candidates.items():
        require(digest(file(d,name))==sha, '对照候选已变化')
        if sha!=source:
            require(file(d,name).stat().st_mtime_ns>=since, '请先构思再试稿')
        if (d/(name+'.proof.json')).exists():
            proof=read(d,name+'.proof.json')
            require(proof['source']==source and proof['output']==sha and not proof['control']
                    and proof.get('direction')==direction
                    and proof['vision']==digest(file(d,VISION)), '试稿记录不匹配，或误选零调整对照')
            require(all(digest(file(d,f))==h for f,h in proof['masks'].items()),'蒙版已变化')
            steps.check_native(d, name, proof, plan, read)
            if sha==result and proof['recipe']['layers']:
                require(baseline!='none','局部试稿需有对照基底')
                if proof['recipe']['global']:
                    require(baseline!='original','局部试稿请比较同一全局底稿')
            proofs[name]=proof
        elif sha!=source:
            # External editors do not expose the built-in renderer trace.
            # Bind their ordered manual journal to the same candidate.
            require((d/(name+'.steps.json')).is_file(),'外部显影请提供逐步参数记录 '+name+'.steps.json')
            record=read(d,name+'.steps.json')
            steps.check_external(record,source,sha)
            if record.get('workflow')=='phone-v1':
                steps.check_phone(d,name,record,plan,direction,sha==result,read,file,digest)
            proofs[name]={'external':record}
    if 'focus' in key:
        verify_finalist_bases(key['focus'],proofs)
    selected=next(n for n,h in candidates.items() if h==result)
    if 'selected' in seen:
        receipt=dict(name=selected,hash=result,kind='external-or-unrecorded')
        if 'recipe' in proofs[selected]:
            summary=proofs[selected]['trace']['steps']
            receipt['kind']='native'
            receipt['global']=summary[0]['values']
            receipt['layers']=[dict(step=s['n'],reason=s['reason'],changedAtAdd=s['impact']['changed'])
                               for s in summary[1:]]
        require(seen['selected']==receipt, '揭晓时的成片与实际文件或局部步骤不符')
    if selected in proofs and 'recipe' in proofs[selected]:
        recipe=proofs[selected]['recipe']
        if recipe['layers'] and recipe['global']:
            require(baseline in proofs and 'recipe' in proofs[baseline] and proofs[baseline]['recipe']['global']==recipe['global']
                    and not proofs[baseline]['recipe']['layers'], '须使用相同全局设置且无局部的底稿')
        elif recipe['layers']:
            require(baseline=='original','纯局部试稿以原片为底稿')
        else:
            require(baseline=='none','未用局部请写 none')
    return fingerprint([key,seen,proofs])

def preview_pair(d, source, result):
    pair = read(d,'pair.json')
    require(pair['source']==source and pair['result']==result
            and digest(file(d,'before.jpg'))==pair['before']
            and digest(file(d,'after.jpg'))==pair['after'], '网页对照与审核稿不符')
    require(isinstance(pair.get('encoding'),dict),'网页对照缺少实际的导出参数，请重新制作预览')
    steps.check_preview(pair['encoding'],[file(d,'before.jpg'),file(d,'after.jpg')])
    return fingerprint(pair)

def preview_delta(full, web):
    # Do not compare adjacent-pixel differences across different scales.
    return {side:{k:{v:round(web[side][k][v]-full[side][k][v],2)
                     for v in ('Y','RG','GB','span','nearWhitePct')} for k in evidence.ROLES}
            for side in ('original','edited')}


def collect(d, plan, name, out, web):
    source = file(d,'original')
    regions=plan['trial']['regions']
    if web:
        pair=preview_pair(d, plan['source']['sha'],out['sha'])
        a,b=file(d,'before.jpg'),file(d,'after.jpg')
        report=evidence.summary(a,b,regions,web=True)
        w,h=report['source']['size']
        W,H=out['pixels']
        require(abs(w*H-h*W)<=max(W,H) and w<=W and h<=H,'网页预览构图或尺寸异常')
        return dict(pair=pair, preview=report)
    base=plan['baseline']
    report=evidence.summary(source,file(d,name),regions)
    if base not in ('none','original'):
        require(image_info(file(d,base))['pixels']==out['pixels'],'关闭局部的整体稿应与成片同尺寸')
        _,common,_=evidence.load(file(d,base))
        evidence.local_effect(report,evidence.zone_samples(common,regions))
    elif base=='original':
        evidence.local_effect(report,report['original'])
    return report


def run(folder, action, name=None, note=None, *, goals=None, sheet=None, match=None, risk=None):
    d = Path(folder).resolve(strict=True)
    require(d.parent.parent == ROOT.resolve(), '请指明单张照片目录')
    m = read(d, 'info.json')
    expires = m['expires']
    require(time.time() < expires, '原图已过期')
    original = file(d, 'original')
    require(m['group'] == d.parent.name and original.stat().st_size == m['size']
            and digest(original) == m['sha'], '批次或原片不匹配')
    identity = {k:m[k] for k in ('group','number','id','sha','expires')}
    if action == 'start':
        require(not (d/PLAN).exists(), '本张已有记录，直接补充即可')
        save(d/PLAN, dict(photo=identity, source=image_info(original),
                          decisions=dict.fromkeys(FIELDS,''), baseline='',
                                trial=dict(mode='',counter='',regions=evidence.template())), expires)
        return PLAN
    plan = read(d, PLAN)
    require(plan['photo'] == identity and plan['source'] == image_info(original), '记录与原片不符')
    if action == 'vision':
        require(not (d/VISION).exists(), '本张构思已锁定')
        notes = reading(plan)
        marker = analysis_marker(d, notes, identity)
        goals, trial = three(goals), challenge(plan)
        check_regions(original, plan['source']['pixels'], trial['regions'])
        intent = dict(photo=identity, reading=notes, goals=goals, trial=trial, at=time.time_ns())
        save(marker, dict(source=m['sha'],expires=expires), expires)
        save(d/VISION, intent, expires)
        return VISION
    require((d/VISION).exists(), '请先记录修前构思')
    intent = read(d, VISION)
    require(intent['photo']==identity and three(list(intent['goals'].values()))==intent['goals'], '构思与照片不符')
    require(intent.get('reading')==reading(plan), '修前观察已变化，请核对本张原始分析')
    require(intent.get('trial')==challenge(plan), '修前方向或取样区已变化')
    vision = digest(file(d,VISION))
    direction = directions(d,intent,vision)
    if action=='show':
        return recall(intent)
    # Document a failed attempt before a winner exists. This cannot count as a
    # pass, change the locked observations or remove any delivery requirement.
    failures=[]
    for field in FIELDS:
        v = plan['decisions'].get(field)
        if not (isinstance(v, str) and v.strip()):
            failures.append('待补充：'+field)
    rejecting=action in ('return','rethink')
    if not rejecting and failures:
        raise ValueError(failures[0])
    require(isinstance(name,str) and name.strip(), '请指定实际稿件，未选出稿件时可用 original 记录退回')
    candidate=file(d,name)
    out = image_info(candidate)
    if out['bytes']>200*1024*1024:
        failures.append('文件超过网站单张上限')
    if out['pixels']!=plan['source']['pixels']:
        failures.append('原幅成片尺寸不符')
    if out['bytes']*5<m['size']*4:
        failures.append('成片小于原片的 80%')
    if not rejecting and failures:
        raise ValueError(failures[0])
    require(out['sha']==m['sha'] or candidate.stat().st_mtime_ns>=intent['at'], '须在构思后制作成片')
    parts=[vision,direction,digest(file(d,PLAN)),out['sha']]
    failed_sheet=None
    if rejecting and name=='original' and sheet:
        # With no winning file, distinct completed comparisons can have the
        # same plan and original. Keep both instead of overwriting either.
        require(sheet.startswith('compare-') and sheet.endswith('.png'), '退回请用对应的换序图')
        keyfile=read(d,sheet+'.json')
        sheet_data=file(d,sheet)
        require(sheet_data.stat().st_mtime_ns>=intent['at'] and digest(sheet_data)==keyfile['sha']
                and any(x['name']=='original' and x['hash']==m['sha'] for x in keyfile['key']),
                '退回记录与本张对照不符')
        files=['','.json','.review.json']
        if 'focus' in keyfile:
            files.extend(['.first.json','.focus.png'])
        failed_sheet={sheet+suffix:digest(file(d,sheet+suffix)) for suffix in files}
        parts.append(sheet)
    key = fingerprint(parts)
    def report_path(index):
        return d / ('evidence-'+key+'-'+str(index)+'.json')
    log = d / ('review-' + key + '.json')
    data = dict(photo=identity, plan=plan, vision=vision, direction=direction,output=out, rounds=[])
    if failed_sheet:
        data['failedComparison']=failed_sheet
    if log.exists():
        old = read(d,log.name)
        require(all(old[k]==data[k] for k in data if k!='rounds'), '该记录已失配')
        data = old
    done = data['rounds']
    count=len(done)
    if action=='rethink':
        require(done and done[-1]['decision']=='return' and note and note.strip(),
                '改判前先退回当前稿，再写明推翻原判断的证据')
        new=three(goals)
        require(new!=intent['goals'],'改判需有新预期')
        entry=dict(log=log.name,rejection=fingerprint(data),why=note.strip(),
                   before=intent['goals'],after=new,at=time.time_ns())
        save(d/HISTORY,[*intent.get('history',[]),entry],expires)
        return '已保留原构思与退回记录。请按新方向重新制作候选、对照并从一审开始。'
    require(count<=len(ROUNDS) and all(r['stage']==ROUNDS[i] and r['note'].strip()
            and r['decision']=='pass' for i,r in enumerate(done))
            and len({r['note'] for r in done})==count,'本稿已退回或记录无效，请重新五审')
    if count:
        first=done[0]
        require(first['comparison']==comparison(d,first['sheet'],m['sha'],out['sha'],intent['at'],plan,direction), '对照记录已变化')
    for index in range(1,count):
        v=done[index].get('risk')
        require(isinstance(v,str) and v.strip() and v!=done[index]['note'], '缺少独立的风险判断')
        if index in (2,3):
            report=read(d,report_path(index).name)
            require(done[index].get('evidence')==fingerprint(report) and report['review']==key,
                    '检测记录已变化，重新核实')
    require(len({item['risk'] for item in done[1:]})==max(count-1,0),'每轮需要独立的风险判断')
    if count>=4:
        require(done[3]['pair']==preview_pair(d,m['sha'],out['sha']), '预览已变化')
    if action=='inspect':
        require(count in (2,3),'请在三审前检查原幅，四审前重新检查网页')
        result=collect(d,plan,name,out,count==3)
        if count==3:
            result['vsFull']=preview_delta(read(d,report_path(2).name)['results'],result['preview'])
        report=dict(review=key,stage=count+1,results=result)
        save(report_path(count),report,expires)
        return json.dumps(result,ensure_ascii=False,indent=2)
    if action in ('check','receipt'):
        require(count==len(ROUNDS), f'已通过 {count}/5，尚未完成五审')
        require(three(list(done[4]['match'].values()))==done[4]['match']
                and all(done[4]['match'][k]!=intent['goals'][k] for k in GOALS),'终审需写出实际看到的证据')
        require(time.time()<expires, '原图已过期')
        if action=='receipt':
            return dict(source=m['sha'],result=out['sha'],vision=vision,
                        rounds=[dict(stage=i+1,note=fingerprint([key,r])) for i,r in enumerate(done)])
        return '五审记录与原幅文件一致。SHA-256 '+out['sha']
    require(action in ('pass','return') and count<len(ROUNDS) and note and note.strip(), '请逐轮填写实际观察与结论')
    require(note.strip() not in [r['note'] for r in done], '每轮应记录各自的观察')
    entry=dict(stage=ROUNDS[count], decision=action, note=note.strip(), at=time.time())
    if action=='return':
        entry['rejectedFile']=name
        entry['incomplete']=failures
    if action=='pass':
        if count==0:
            entry.update(sheet=sheet,comparison=comparison(d,sheet,m['sha'],out['sha'],intent['at'],plan,direction))
            if plan['trial']['mode']=='fork':
                candidates=read(d,sheet+'.review.json')['leftToRight']
                entry['directions']=evidence.alternatives(d,candidates,plan['trial']['regions'])
        if count==4:
            entry['match']=three(match)
            require(all(entry['match'][k]!=intent['goals'][k] for k in GOALS),'终审请写实看结果，不照抄预期')
        if count:
            require(isinstance(risk,str) and risk.strip() and risk.strip()!=entry['note']
                    and all(risk.strip()!=r.get('risk') for r in done), '本轮需另写 --risk '+QUESTIONS[count])
            entry['risk']=risk.strip()
        if count in (2,3):
            path=report_path(count)
            require(path.is_file(), '请先运行 inspect 查看这一轮的原幅或网页读数')
            report=read(d,path.name)
            actual=collect(d,plan,name,out,count==3)
            if count==3:
                actual['vsFull']=preview_delta(read(d,report_path(2).name)['results'],actual['preview'])
            require(report['review']==key and report['stage']==count+1 and report['results']==actual,'检测依据已改变，重新检查')
            entry['evidence']=fingerprint(report)
        if count==3:
            entry['pair']=preview_pair(d,m['sha'],out['sha'])
    done.append(entry)
    save(log,data,expires)
    if action=='return':
        return '已退回。返修后重新五审。'
    if 'directions' in entry:
        return '二审请核实竞争稿是否有实质分歧并另记 --risk。'+json.dumps(entry['directions'],ensure_ascii=False)
    if count==3:
        return '终审请检查原问题是否解决、保留处有无损伤，再逐项对照预期。'+recall(intent)
    return '下一轮：'+ROUNDS[count+1]+'。另记 --risk '+QUESTIONS[count+1] if count+1<len(ROUNDS) else '五轮已记录，请执行 check 核对文件。'

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=('start','vision','show','inspect','pass','return','rethink','check'))
    parser.add_argument('folder')
    parser.add_argument('name',nargs='?')
    parser.add_argument('note',nargs='?')
    parser.add_argument('--goals',nargs=3)
    parser.add_argument('--risk', help='本轮独立的反方或风险观察')
    parser.add_argument('--match',nargs=3)
    parser.add_argument('--sheet',help='同目录下的换序对照图文件名')
    a=parser.parse_args()
    try:
        if a.action in ('check','pass','return','rethink','inspect') and not a.name:
            parser.error('需要同目录的成片文件名')
        print(run(a.folder,a.action,a.name,a.note,goals=a.goals,sheet=a.sheet,match=a.match,risk=a.risk))
    except (ValueError,KeyError,TypeError,OSError) as e:
        parser.error(str(e))
