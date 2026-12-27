"""Check per-photo operation journals. No files are uploaded or rewritten."""
import re
from PIL import Image


def require(ok, why):
    if not ok:
        raise ValueError(why)


def filled(text):
    return isinstance(text,str) and bool(text.strip())


def check_native(d, name, proof, plan, read):
    log=proof.get('trace')
    require(isinstance(log,dict) and log.get('version')==1,'需要带逐步参数的试稿记录')
    recipe=proof['recipe']
    require(read(d, name.rsplit('.',1)[0]+'.recipe.json')==recipe,'试稿配方已变化，请保留原配方并另起新稿')
    src,out=log['input'],log['output']
    require(src['file']==proof['source'] and src['size']==plan['source']['pixels']
            and src['bytes']==plan['source']['bytes'] and src['profile']==plan['source']['profile']
            and src['size']==out['size'] and src['icc']==out['icc']
            and out['profile']==src['profile'] and out['file']==proof['output']
            and out['readback'] is True and out['bytes']==(d/name).stat().st_size,
            '逐步记录的源文件、尺寸、色域或导出信息不符')
    values=[recipe['global'],*recipe['layers']]
    reasons=[recipe['reason'],*recipe['layerNotes']]
    require(len(log['steps'])==len(values)==len(reasons),'需逐层填写实际参数和理由')
    mask_names={v['mask'] for v in values[1:] if v.get('mask')}
    require(set(proof['masks'])==mask_names,'蒙版与逐步记录不匹配')
    w,h=src['size']
    previous=src['pixels']
    for n,s in enumerate(log['steps']):
        require(s['n']==n+1 and s['task']==('local' if n else 'global') and filled(reasons[n])
                and s['values']==values[n] and s['reason']==reasons[n].strip(),'调整顺序、参数或理由不符')
        require(s['input']==previous and re.fullmatch('[0-9a-f]{64}',s['output']),'步骤间的像素记录不连续')
        previous=s['output']
        impact=s['impact']
        changed=impact['changed']
        require(0<=changed<=w*h and 0<=impact['lighter']+impact['darker']<=changed
                and abs(changed*100/(w*h)-impact['percent'])<=.00051,'局部变化数量与实际尺寸矛盾')
        require((changed==0)==(s['input']==s['output']),'变化记录和像素摘要矛盾')
    require(previous==out['pixels'] and log['steps'][-1]['renderStats']==proof['stats'],
            '逐步记录与最终交付结果不符')


def check_external(record, source, result):
    require(record.get('version')==1 and record.get('source')==source and record.get('result')==result,
            '外部调整记录与原图或成片不符')
    require(filled(record.get('tool')) and filled(record.get('toolVersion')),'外部工具和版本未记录')
    items=record.get('steps')
    require(isinstance(items,list) and len(items)>=2,'请记录实际操作和导出参数')
    for n,s in enumerate(items,1):
        require(isinstance(s,dict) and s.get('n')==n and s.get('decision') in ('keep','revert')
                and all(filled(s.get(k)) for k in ('action','area','reason')),'外部步骤需依次记录作用区、理由和决定')
        params=s.get('parameters')
        require(isinstance(params,dict) and bool(params) and all(filled(k) and v is not None and
                (not isinstance(v,str) or filled(v)) for k,v in params.items()),'必须提供本步实际参数')
    require(any(s['decision']=='keep' and s['action']!='export' for s in items[:-1])
            and items[-1]['action']=='export' and items[-1]['decision']=='keep','请记下实际保留的调整和最后的导出步骤')


def check_views(d, sheet, review, base, read, file, digest):
    """Recheck the three-position comparison when inspecting an exported phone trial."""
    pack=read(d,sheet+'.json')
    require(pack.get('purpose')=='prelocal' and review.get('manifest')==digest(file(d,sheet+'.json')),
            '换位清单与底稿选择不符')
    focus=pack['focus']
    cycle=focus['cycle']
    names=[item['name'] for item in pack['key']]
    orders=[names,focus['order'],cycle['order']]
    require(focus.get('rotation')=='cyclic-v2' and focus.get('allMoved') is True
            and len(names)==len(set(names))==3 and 'original' in names
            and all(sorted(row)==sorted(names) for row in orders)
            and all(len(set(col))==3 for col in zip(*orders))
            and len({item['view']['rgb'] for item in pack['key']})==3,
            '三次换位应覆盖三个不同版本和三个位置')
    for suffix,item in [('',pack),('.focus.png',focus),('.cycle.png',cycle)]:
        require(digest(file(d,sheet+suffix))==item['sha'],'换位对照页已变化')
    for item in pack['key']:
        require(digest(file(d,item['name']))==item['hash'],'换位候选已变化')
    first=read(d,sheet+'.first.json')
    second=read(d,sheet+'.second.json')
    require(second.get('manifest')==first.get('manifest')==review['manifest']
            and second.get('first')==digest(file(d,sheet+'.first.json'))
            and all(review.get(k)==v for k,v in first.items())
            and review.get('second')==second.get('response') and review.get('agrees') is True,
            '换位意见与留存记录不一致')
    for order,note in zip(orders,[first,review['second'],review['third']]):
        require(note.get('leftToRight')==order and filled(note.get('firstLook'))
                and type(note.get('pick')) is int and note['pick']==order.index(base)+1
                and note.get('selected') and note['selected']['name']==base,
                '换位后的三次观察没有选中同一底稿')


def check_phone(d, name, record, plan, direction, chosen, read, file, digest):
    """Bind the optional phone workflow to the actual baseline, recipe and mask."""
    require(record.get('workflow')=='phone-v1' and re.fullmatch(r'[a-zA-Z0-9_-]{1,64}\.png',name),
            '调节试稿文件名与记录不符')
    source=plan['source']
    locked=dict(source=source['sha'],vision=digest(file(d,'vision.json')),direction=direction,
                pixels=source['pixels'],profile=source['profile'])
    require(record.get('locked')==locked,'手机调节稿的构思、方向或输入已变化')
    spec=name[:-4]+'.phone.json'
    require(digest(file(d,spec))==record.get('recipe'),'手机参数文件已变化')
    recipe=read(d,spec)
    require(all(recipe.get(k)==v for k,v in locked.items()),'手机建议或实际参数不再对应本张构思')
    items=record['steps']
    export=items[-1]['parameters']
    require(export.get('format')=='PNG' and export.get('depth')==8 and export.get('readback') is True
            and export.get('profile')==source['profile'] and export.get('dimensions')==source['pixels']
            and export.get('proofBytes')==file(d,name).stat().st_size,'试稿尺寸、颜色或无损回读记录不符')
    if record['phase']=='global':
        require([step['action']for step in items]==['global','export'],'全局稿中混入了局部记录')
        values=items[0]['parameters']
        require(values.get('studioInput')==recipe.get('studio') and values.get('iPhoneSuggestionOnly')==recipe.get('ios')
                and values.get('translation')==recipe.get('translation') and values.get('neutralExact') is True
                and len(values.get('controls',{}))==15 and items[0]['reason']==recipe.get('reason','').strip(),
                '手机建议、实际调节或中性检查不符')
        require(not chosen or plan.get('baseline')=='none','全局稿没有附加局部，请写 none')
        return
    require(record['phase']=='local' and items[-2]['action']=='local','局部记录缺失')
    step=items[-2]
    values=step['parameters']
    b=values['basis']
    require(b==recipe['basis'] and values.get('options')==recipe['options'] and values.get('protect')==recipe['protect'].strip()
            and step['area']==recipe['area'].strip() and step['reason']==recipe['reason'].strip(),
            '局部位置、保护对象或参数已变化')
    require(values.get('maskFile')==recipe['mask'] and digest(file(d,recipe['mask']))==values.get('mask'),
            '局部灰度蒙版已变化')
    if 'brush' in recipe or 'brush' in values:
        coverage=values.get('coverage',{})
        require(isinstance(recipe.get('brush'),dict) and values.get('brush')==recipe['brush']
                and recipe['mask']==name[:-4]+'-mask.png' and coverage.get('active',0)>0
                and coverage.get('zero',0)>0 and coverage['active']+coverage['zero']==source['pixels'][0]*source['pixels'][1]
                and coverage['zero']==values.get('report',{}).get('protectedPixels'),
                '手绘范围、保护像素或笔触记录不符')
        if recipe['brush'].get('requireZero'):
            require(coverage.get('windows',{}).get('protect',{}).get('peak')==0,'保护区应无作用')
    base=b['base']
    require(digest(file(d,base))==b['baseHash'],'局部调整所用底稿已变化')
    require(not chosen or plan.get('baseline')==base,'须加入本次局部所用的实际底稿')
    if b.get('kind')=='apple':
        require(base=='original' and filled(b.get('confirmation')),'请核实手机已调版本的来源')
    else:
        require(b.get('kind')=='chosen' and re.fullmatch(r'compare-[a-f0-9]{12}\.png',b.get('sheet','')),
                '缺少实际全局试选记录')
        path=b['sheet']+'.review.json'
        review=read(d,path)
        require(digest(file(d,path))==b.get('decision') and review.get('purpose')=='prelocal'
                and review.get('baseChoice')==base,'底稿选择与换位记录不匹配')
        if 'third' in review:
            check_views(d,b['sheet'],review,base,read,file,digest)
    if base=='original':
        require(len(items)==2 and b['baseHash']==locked['source'],'原片底稿被重复应用了全局')
    else:
        parent=base+'.steps.json'
        require(digest(file(d,parent))==b['journal'],'全局底稿的操作记录已变化')
        previous=read(d,parent)
        check_external(previous,locked['source'],b['baseHash'])
        require(previous.get('phase')=='global' and items[:-2]==previous['steps'][:-1],
                '局部调整没有继承原全局试稿')
        check_phone(d,base,previous,plan,direction,False,read,file,digest)
    report=values['report']
    require(report['protectedPixels']>0 and report['changed']>0 and values['blendError']<=1,
            '请复核编辑范围和过渡区')


def check_preview(encoding, paths):
    require(encoding['format']=='jpeg' and encoding['version']==1 and encoding['profile']=='srgb'
            and 1<=encoding['quality']<=100 and encoding['subsampling']=='4:4:4'
            and encoding['bytes']==[p.stat().st_size for p in paths],'网页预览编码记录有误')
    for p in paths:
        with Image.open(p) as im:
            require(im.format=='JPEG' and list(im.size)==encoding['size'],'网页图片与编码尺寸不符')
