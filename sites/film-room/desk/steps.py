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


def check_preview(encoding, paths):
    require(encoding['format']=='jpeg' and encoding['version']==1 and encoding['profile']=='srgb'
            and 1<=encoding['quality']<=100 and encoding['subsampling']=='4:4:4'
            and encoding['bytes']==[p.stat().st_size for p in paths],'网页预览编码记录有误')
    for p in paths:
        with Image.open(p) as im:
            require(im.format=='JPEG' and list(im.size)==encoding['size'],'网页图片与编码尺寸不符')
