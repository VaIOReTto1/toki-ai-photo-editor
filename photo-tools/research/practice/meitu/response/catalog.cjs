'use strict'
// One row per comparison, not per frame, crop, peak, sign, reviewer, or reference.
// The first column in "tags" indexes signs for navigation only. It is NOT a causal label.
const assert=require('node:assert/strict')
const fs=require('node:fs'),path=require('node:path')
const {keys,normalize}=require('../../../../phone/meitu.cjs')
const panels=require('./recordings/panels.json')
const articles=require('./articles/mobile-cases.json')
const old=require('../sliders/sources.json')
const details=require('./details/sources.json')
const autumn=require('./autumn/autumn-data.json')
const texture=require('./texture/sources.json')
const portrait=require('./portrait/sources.json')
const street=require('./street/sources.json')
const ambient=require('./ambience/sources.json')
const readouts=require('./ambience/ui-readings.json')
const bridge=require('./fresh/sources.json')
const ui=require('./fresh/ui-readings.json')
const south=require('./sea/sources.json')
const garden=require('./garden/source.json')
const colours=require('./colour-check/sources.json')
const holds=require('./recordings/holds.json')
const label={direct:'同项截图',held:'录屏停留',context:'有条件',short:'短读数',cut:'切走前',mixed:'混合',null:'对照'}
const candidateMap={
  road:['-暗部','+暗部'],
  curtain:['+智能补光'],
  pond:['+亮度','-对比度','+高光',null,'-暗部','+亮度','+对比度','+高光','-暗部','+智能补光'],
  flowers:['-亮度','-对比度','+高光','-暗部','+饱和度',''],
  dress:['-高光','+亮度','+色温','+色调','',''],
  beach:['+智能补光','+色温',null],
  plaid:['+饱和度','-色温'],
  fountain:['+饱和度','-HSL-色相-绿色','+HSL-饱和度-蓝色',''],
  // All three simultaneous changes remain ONE mixed comparison.
  markers:['-HSL-色相-红色 +HSL-饱和度-红色 +HSL-明度-红色',null],
  canal:['+色调',null],lake:[null]
}
const negative=new Set(['curtain','cold','green','less','whiten','yellow','coolDesk','denimMinus',
  'groveHi','groveLo','groveSat','groveTemp','groveTint','plantTemp'])
const marker=x=>x<0?'-':'+'
const present=x=>x>0?'+'+x:String(x).replace('-','−')
const signed=(s,k)=>marker(s)+k
function catalogue(){
  const rows=[],excluded=[]
  for(const [code,doc] of [['S',old],['D',details],['T',texture],['A',autumn]]){
    for(const t of doc.trials){
      const from=[t.source].flat().map(k=>doc.sources?.[k]||{url:doc.source})
      const name=t.id==='plantGreenSat'?'HSL-饱和度-绿色':t.control
      const tags=keys.includes(name)&&t.kind!=='null'?[signed(t.direction??(negative.has(t.id)?-1:1),name)]:[]
      const setting=t.setting??({1:'偏右','-1':'偏左',0:'画面相同'})[t.direction]
      const scene=t.scene||from[0].scene||'秋树与石块'
      rows.push({id:code+'-'+t.id,urls:from.map(t=>t.url),scene,kind:t.kind,control:name,setting,tags,
        narrow:t.id==='red',note:t.id==='red'?'近红样本不足，仅支持检查是否命中目标色':t.note})
    }
  }
  for(const c of articles.cases){
    assert.equal(candidateMap[c.id].length,c.comparisons.length)
    c.comparisons.forEach((v,i)=>{
      const id='P-'+c.id+'-'+v.from+'-'+v.to
      const mapped=candidateMap[c.id][i]
      assert.equal(v.grade==='X',mapped===null)
      if(v.grade==='X'){excluded.push(id);return}
      const tags=mapped?mapped.split(' '):[]
      const control=tags.length===1?tags[0].slice(1):tags.length?'红色 HSL 联动':'其他'
      rows.push({id,urls:[c.source.url],scene:c.scene,control,setting:v.change,
        kind:({A:'direct',B:'context',C:'mixed'})[v.grade],tags,note:(['P-flowers-1-2','P-flowers-6-7','P-dress-1-2'].includes(id)?
          '只有一端有分区测量，这一步仅作目视比较。':c.id==='road'?'旧版暗部与新版暗部改善不能直接对应。':
          c.id==='markers'?'红色三项同变，色相 −12、饱和度 +100、明度 +100。':'')+v.limit})
    })
  }
  for(const [slug,s] of Object.entries(panels)){
    for(const [i,x] of s.steps.entries()){
      const end=x.path.at(-1)[1]
      const tier=x.control==='智能补光'
      const setting=tier?'关 → 第二档':present(x.path[0][1])+' → '+present(end)
      const tags=keys.includes(x.control)?[signed(end,x.control)]:[]
      rows.push({id:'V-'+slug+'-'+(i+1),urls:[s.url],scene:s.scene,control:x.control,
        setting,kind:x.lastReading,tags,note:x.note})
    }
  }
  // These later additions use a narrower inclusion rule: extra repeat views, mechanical
  // checks, filters and local skin treatments stay in the reports only.
  for(const t of portrait.trials){
    if(['repeat','null'].includes(t.kind))continue
    const s=portrait.sources[t.source]
    rows.push({id:'F-'+t.id,urls:[s.url],scene:s.scene,control:t.control,kind:t.kind,
      setting:t.setting,tags:[signed(t.direction,t.control)],note:t.note})
  }
  for(const [id,control,setting,sign,note] of [
    ['04ab','HSL-饱和度-红色','红色色相 −10 → 红色饱和度 +25',1,'红色色相标记仍在，前序有滤镜等处理。'],
    ['04bc','HSL-饱和度-橙色','红色饱和度 +25 → 橙色饱和度 −20',-1,'前一色组的数值隐藏。注意同一件红橙衣物。'],
    ['13ab','对比度','亮度 −10 → 对比度 +40',1,'已用 MW5。'],
    ['13bc','高光','对比度 +40 → 高光 +40',1,'已有亮度、对比度状态点。'],
    ['13cd','暗部','高光 +40 → 阴影 +20',1,'旧中文名可有差异。按相邻页作有条件比较。'],
    ['15ab','颗粒','结构 +40 → 颗粒 +60',1,'结构仍有灰点，未能复读原值。']
  ]){
    rows.push({id:'W-'+id,urls:[street.article],scene:id.startsWith('04')?'红橙衣与店门':'街边行人、深墙与路面',
      control,kind:'context',setting,tags:[signed(sign,control)],note})
  }
  for(const [id,control] of [['3cd','亮度'],['3de','色温'],['6cd','对比度'],['6de','氛围']]){
    const end=readouts[id[0]+id[2]].value
    rows.push({id:'B-'+id,urls:[ambient[id[0]+'-2'].page],scene:id[0]==='3'?'已有白蓝滤镜的人像':'已有月光滤镜的人像',
      control,kind:'context',setting:'前值未逐项显示 → '+present(end),tags:[signed(end,control)],
      note:id==='6de'?'之前对比度 −20。不能由正向推断负向，也不能把连续两步当独立实验。':'前序处理及隐藏设置见相邻面板。'})
  }
  // Fg is a page handover showing ordinary saturation at zero. No extra exposure
  // step is visible. The Thai panel identification is conditional, not a calibration.
  for(const [id,control,note] of [
    ['Fcd','亮度','森林 M2 已用，起始亮度没有读数。'],
    ['Fde','光感','界面图标与相邻项目对应中文光感。± 曝光是另一控件。先有森林 M2 和亮度 +20。'],
    ['Fef','氛围','承接亮度和负向光感。后续换页到全局饱和度零点时共同区域平均亮度基本不动。'],
    ['Fgh','HSL-饱和度-绿色','跨页且原通道数值未显示，色相柄近中点，不能断定为零。'],
    ['Fhi','HSL-饱和度-蓝色','前一绿色饱和度 +40 的设置在此页隐藏，观察此前后的同一片草和天空。']
  ]){
    const panel=ui['F'+id[2]],value=panel.value??panel.saturation
    rows.push({id:'K-'+id,urls:[bridge[panel.source].page],scene:'森林滤镜后的湖畔木桥人像',
      control,kind:'context',setting:'前值未逐项显示 → '+present(value),tags:[signed(value,control)],note})
  }
  // Only the published panel-to-panel comparisons below enter the ledger. The
  // additional matched patches, selected holds and sequences reuse these observations.
  for(const t of south.trials)rows.push({...t})
  const [h,s,l]=garden.values
  rows.push({id:'J-garden',urls:[garden.page],scene:'花田人像与深色背带裙',control:'红色 HSL 联动',
    setting:'左图起值未知 → 色相 '+present(h)+'、饱和度 '+present(s)+'、明度 '+present(l),kind:'mixed',
    tags:[signed(h,'HSL-色相-红色'),signed(s,'HSL-饱和度-红色'),signed(l,'HSL-明度-红色')],
    note:'同页涉及换发色。前后图并未排除额外操作，不能把发色变化归给红色 HSL，更不能拆到某个滑杆。'})
  for(const [id,control,setting,note] of [
    ['warm','色温','全局饱和度 0 页 → 色温 +42','只能读到左栏饱和度的起值。'],
    ['tint','色调','色温 +42 页 → 色调 +26','色温下方有白点，无法再读其数值。整体色浓近乎不动，前额与袖口变化相反。']
  ])rows.push({id:'EN-'+id,urls:[colours.pages.MTO],scene:'浅墙前的牛仔外套人像',control,
    setting,kind:'context',tags:['+'+control],note})
  for(const [id,control,setting,note] of [
    ['edge','锐化','色温 −11 页 → 锐化 +30','有多个前序滤镜，取样仅为露出的织物。不能推断人物或背景的改善。'],
    ['texture','清晰度','锐化 +30 页 → 清晰度 +26','锐化下方没有可读状态点，不能确认它被保留。仍为同一窄条织物的混合对照。']
  ])rows.push({id:'TW-'+id,urls:[colours.pages.DCT],scene:'室内织物与编织边缘',control,
    setting,kind:'mixed',tags:['+'+control],note})
  // Verified phone panels only. Geometry checks and reference photos stay separate.
  rows.push(...require('../light-scenes/increment.cjs').map(r=>({...r,urls:[...r.urls],tags:[...r.tags]})))
  rows.push(...require('../turning-points/increment.cjs').map(r=>({...r,urls:[...r.urls],tags:[...r.tags]})))
  assert.equal(new Set(rows.map(x=>x.id)).size,rows.length)
  for(const r of rows){
    assert(Object.hasOwn(label,r.kind))
    assert(r.scene&&r.setting&&r.urls.every(u=>u.startsWith('https://')))
    for(const tag of r.tags)normalize({[tag.slice(1)]:tag[0]==='+'?1:-1})
  }
  return {rows,excluded}
}
function directions(){
  const result=[]
  for(const k of keys)for(const sign of [1,-1]){
    try{normalize({[k]:sign})}catch(e){if(e instanceof RangeError&&sign===-1)continue;throw e}
    result.push(signed(sign,k))
  }
  return result
}
const tiers=['同项截图或停留','相邻有条件','仅混合','仅拖动','仅目标稀少','待核']
function oppositeSignRefs(tag){
  const refs=[]
  for(const [key,clip] of Object.entries(panels)){
    for(const [i,s] of clip.steps.entries()){
      if(s.control!==tag.slice(1)||signed(s.path.at(-1)[1],s.control)===tag)continue
      if(s.path.some(([,v])=>v&&signed(v,s.control)===tag))refs.push('V-'+key+'-'+(i+1))
    }
  }
  return refs
}
function build(rows){
  const all={}
  for(const t of directions()){
    const candidates=rows.filter(r=>r.tags.includes(t))
    const buckets=tiers.map(()=>[])
    for(const r of candidates){
      const index=r.narrow?4:['direct','held'].includes(r.kind)?0:r.kind==='context'?1:r.kind==='mixed'?2:3
      buckets[index].push(r.id)
    }
    for(const id of oppositeSignRefs(t)){
      const row=rows.find(r=>r.id===id)
      assert.equal(row.control,t.slice(1))
      buckets[3].push(id)
    }
    // Keep the table small. Full links and every constituent step are in observations.md.
    const best=buckets.findIndex(list=>list.length)
    all[t]=[tiers[best<0?5:best],...buckets.flat()]
  }
  return all
}

const count=(rows,fn)=>Object.fromEntries([...new Set(rows.map(fn))].map(k=>[k,rows.filter(r=>fn(r)===k).length]))
const scope=x=>x.kind!=='null'&&x.tags.length>0
function stats(rows,all){
  const actions=rows.filter(r=>r.kind!=='null')
  const fresh=rows.filter(r=>!r.id.startsWith('S-'))
  return {total:rows.length,actions:actions.length,byGroup:count(rows,r=>r.id.split('-')[0]),byLevel:count(rows,r=>r.kind),
    new:fresh.length,nonNull:fresh.filter(r=>r.kind!=='null').length,
    indexed:rows.filter(scope).length,newIndexed:fresh.filter(scope).length,
    sources:new Set(rows.flatMap(r=>r.urls)).size,
    byDirection:count(Object.values(all),x=>x[0]),
    isolated:Object.keys(all).filter(k=>all[k][0]===tiers[0]),
    untested:Object.keys(all).filter(k=>all[k][0]===tiers[5])}
}
const cell=s=>String(s).replaceAll('|','｜').replaceAll('\n',' ')
function referenceNotes(row,tag){
  if(row.narrow)return '目标稀少'
  if(!row.tags.includes(tag)){
    const [,key,no]=row.id.split('-')
    const seen=holds[key].find(x=>x.step===Number(no))?.holds||[]
    const paused=seen.some(h=>marker(h.value)===tag[0])
    return paused?(row.id==='V-duo-1'?'中途停留，有迟滞':'中途停留'):'中途拖过'
  }
  if(row.kind==='held'){
    const [,key,no]=row.id.split('-')
    const step=panels[key].steps[Number(no)-1]
    const s=step.startSamples
    if(s.length<3||(s.at(-1)-s[0])*5<panels[key].fps)return '终点停留，起点短'
  }
  return label[row.kind]
}
function render(rows,all){
  const statsAll=stats(rows,all)
  const lines=[
    '# 先查这个方向有没有画面依据','',
    '[研究说明](README.md) · [全部对照](observations.md) · [操作与回退](../../../../skills/film-room/美图单项效果.md)','',
    '43 个支持字段，76 个允许方向。下表列每个方向的最好线索及对应观察编号。使用教程中滑杆的位置或移动方向，不能把幅度搬到别的照片。一个操作可以涉及多个方向，有些行还共用起图。总数按操作编号去重。','',
    ...Object.entries(statsAll.byDirection).map(([k,n])=>'- '+k+'　'+n+' 个方向'),
    '',
    '同项截图或停留指同图同控件或录屏中选定、跨至少 0.2 秒的同值终点，起点未必同样稳定，选定终点也未必是最后一帧。其余控件可能已经生效，只有在当时底稿上观察到的增量。相邻有条件指起点没有显示数值、或前序有未核设置等。混合、仅拖动、目标稀少均不足以给单项定性。待核指这一批没有可用于该方向的主记录。','',
    '每条编号旁标明它自己的依据，第三列只指整行最好的一条。有条件也包括同一个入口的不同演示分支，例如绿色色相、饱和度、明度三页不能连读。核对曝光、弱光等名称见[夜景界面核查](lighting-check/README.md)。','',
    '“中途”表示录屏中途曾移到终点的另一侧，不另计一次操作。白裙的暗部 +22 有停留，亮度负向有延迟，饱和度 −2 只是路过。特别注意绿通道。色相拖动时曾短暂越零到 +2，不能判定右侧效果。饱和度 −18 和明度 +25 只在拖动路过。红色三项在白桌和包装纸两张图里一同变化，每张只计一组。[负清晰度](../turning-points/wedding/notes.md)起点未知，[逆光 42](../turning-points/hotel/notes.md)前面还有未拆出的暗处校正。[逆光 100](../turning-points/hue-more/shop.md)未显示该项起点，普通闪光灯在另一页。红色明度另有[玫瑰的双向对照](../light-scenes/rose/README.md)，正负共用同一底图。旧版没有独立青色按钮的界面，不能据蓝色结果推断青色。自然光、弱光、逆光同设另见[补光补充材料](lighting/README.md)，无法拆出三项各自的作用。','',
    '| 控件 | 调整方向 | 最好线索 | 观察编号 |','|---|---|---|---|']
  for(const [tag,[tier,...refs]] of Object.entries(all)){
    lines.push('| '+tag.slice(1)+' | '+(tag[0]==='+'?'正向':'负向')+' | '+tier+' | '+
      (refs.map(id=>'['+id+'](observations.md#'+id.toLowerCase()+')'+'（'+referenceNotes(rows.find(r=>r.id===id),tag)+'）').join('、')||'—')+' |')
  }
  const detail=['# 逐项对照索引','',
    '[按方向查](directions.md) · [研究方法](README.md)','',
    'S 为[首轮](../sliders/README.md)，D 为[细节与褪色](details/README.md)，T 为[质感](texture/README.md)，A 为[秋树](autumn/README.md)，P 为[场景图文](articles/README.md)，V 为[录屏](recordings/README.md)，F 为[三组人像](portrait/README.md)，W 为[街道与店门](street/README.md)，B 为[氛围与亮度](ambience/report.md)，K 为[桥边光感与草地天空](fresh/report.md)，SEA 为[泰语教程](sea/README.md)，J 为[花田与发色](garden/README.md)，EN、TW 为[牛仔人像和室内纹理](colour-check/README.md)。LS 为[红玫瑰、白桌和湖边格裙](../light-scenes/README.md)。TP 为[白裙、红纸、暖色与酒店](../turning-points/README.md)。每一条的起点、可见设置及限制以所属报告为准。同一场景有多步，不把它们当作独立照片。','',
    '教程的原始刻度只为定位画面。录屏的连续读数是基于已有步骤的变化。对照和软件里其他工具也保留在这里，避免混入文字参数。','']
  for(const r of rows){
    detail.push('### '+r.id,'',r.scene+' · '+r.control+' · '+r.setting+' · '+label[r.kind],'',
      ...(r.note?[cell(r.note),'']:[]),
      r.urls.map((u,i)=>'[原教程'+(r.urls.length>1?' '+(i+1):'')+']('+u+')').join(' · '),'')
  }
  return {'directions.md':lines.join('\n')+'\n','observations.md':detail.join('\n'),
    '../../../../phone/meitu-evidence.json':JSON.stringify(all,null,2)+'\n'}
}
module.exports={catalogue,build,stats,directions,tiers,render,referenceNotes}
if(require.main===module){
  const mode=process.argv[2]
  assert(['--write','--check'].includes(mode))
  const {rows,excluded}=catalogue(),all=build(rows)
  for(const [file,data] of Object.entries(render(rows,all))){
    const dest=path.join(__dirname,file)
    if(mode==='--write')fs.writeFileSync(dest,data)
    else assert(fs.readFileSync(dest,'utf8')===data,'Run catalog.cjs --write for '+file)
  }
  console.log(JSON.stringify({...stats(rows,all),excluded}))
}
