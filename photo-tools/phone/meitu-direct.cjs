'use strict'
// Single-photo chat delivery. An editor supplies observations and absolute choices.
// Text-only by default. --photo additionally makes one composition reference from the original.
// The preview never uses the recommended slider values. No external services.
const fs=require('node:fs')
const {keys,normalize,format,parse}=require('./meitu.cjs')
const {inspect}=require('./meitu-meter.cjs')
const {reviewEvidence}=require('./meitu-evidence.cjs')
const {effectLines}=require('./meitu-effects.cjs')
const colour=require('./meitu-colour.cjs')
const {stages}=require('./meitu-preview.cjs')
const allowed=['观察','取舍','验收','调整','同色','裁剪','反馈','保留原片']
const signed=v=>v>0?'+'+v:String(v)

function check(ok,message){if(!ok)throw new Error(message)}
function line(s,k){
  check(typeof s==='string'&&s.trim()&&!/[\u0000-\u001f\u007f-\u009f\u2028\u2029\x60]/u.test(s),k+'须为一行文字')
  return s.trim()
}
function sentence(t){return /[。！？.!?]$/u.test(t)?t:t+'。'}
function fields(dict,permitted,label){
  check(dict&&typeof dict==='object'&&!Array.isArray(dict)&&Object.getPrototypeOf(dict)===Object.prototype,label+'格式有误')
  check(Object.keys(dict).every(k=>permitted.includes(k)),label+'包含未支持字段')
}
function cropDetails(crop){
  if(crop&&Object.hasOwn(crop,'原幅')){
    fields(crop,['原幅'],'保留原幅')
    return {full:true,note:'建议保留原构图。'+sentence(line(crop.原幅,'保留原幅的理由'))}
  }
  fields(crop,['参考尺寸','比例','左','右','上','下','定位','保留'],'裁剪')
  const pair=a=>Array.isArray(a)&&a.length===2&&a.every(n=>Number.isSafeInteger(n)&&n>0&&n<=1000000)
  check(pair(crop.参考尺寸)&&pair(crop.比例),'裁剪须有正向宽高和目标宽高比')
  const [w,h]=crop.参考尺寸,[a,b]=crop.比例,sides=['左','右','上','下']
  check(sides.every(k=>Number.isSafeInteger(crop[k])&&crop[k]>=0),'请逐边提供非负整数裁量')
  const ww=w-crop.左-crop.右,hh=h-crop.上-crop.下
  check(ww>0&&hh>0&&(ww<w||hh<h)&&Math.abs(ww*b-hh*a)<=Math.max(a,b)/2,'裁后尺寸与比例不符或未裁剪')
  const edges=sides.map((k,i)=>{
    if(crop[k]===0)return k+'边不动'
    const pct=crop[k]*100/(i<2?w:h)
    return k+'裁'+(pct<.05?'不到 0.1':'约 '+Number(pct.toFixed(1)))+'%'
  })
  const note='手动裁剪用 '+a+'∶'+b+'，'+edges.join('，')+'。'+sentence(line(crop.定位,'定位'))+sentence(line(crop.保留,'保留'))
  return {full:false,note,width:w,height:h,ratio:[a,b],left:crop.左,right:crop.右,top:crop.上,bottom:crop.下}
}
function cropNote(crop){return cropDetails(crop).note}
function previous(text){
  check(typeof text==='string','请提供同张照片的完整上版文本')
  const values=parse(text)
  check(format(values)===text.replaceAll('\r\n','\n').replace(/\n$/u,''),'上版必须是完整、顺序正确的一段，不接受节选或带说明的输入')
  return values
}
function prepare(plan,prior=null){
  fields(plan,allowed,'单张计划')
  const revision=prior!==null
  const old=revision?previous(prior):normalize({})
  check(revision===Object.hasOwn(plan,'反馈'),'反馈修订须同时提供同一张照片的完整上版和本次反馈')
  const feedback=revision?line(plan.反馈,'反馈'):null
  const summary=['观察','取舍','验收'].map(k=>sentence(line(plan[k],k)))
  check(new Set(summary).size===3,'请区分画面、取舍和验收点')
  const keep=plan.保留原片===true
  check(plan.保留原片===undefined||typeof plan.保留原片==='boolean','保留原片须为布尔值')
  const steps=plan.调整
  check(Array.isArray(steps)&&(keep?steps.length===0:steps.length>0),'调节请逐项列值及用途。保留原片时调整写空数组')
  const next=keep?normalize({}):{...old},notes=new Map()
  for(const entry of steps){
    check(Array.isArray(entry)&&entry.length===3,'每项写字段、绝对值、画面用途')
    const [k,value,note]=entry
    check(keys.includes(k)&&!notes.has(k),'重复或未支持的参数名')
    check(value!==0||revision&&old[k]!==0,'零值会自动补齐。仅撤回上版非零项时明确写 0')
    check(value!==old[k],'只列实际改动，未变项目由上版保留')
    next[k]=value
    notes.set(k,line(note,k+'的用途'))
  }
  const values=normalize(next)
  // A revision may remove the last active slider. The explicit keep path avoids outputting a false reset.
  check(keep||Object.values(values).some(Boolean),'全部撤回请明确选择保留原片')
  const hsl=stages.hsl.filter(k=>values[k])
  const sameColour=hsl.length?line(plan.同色,'使用 HSL 时，同色物件或邻色风险'):null
  check(hsl.length||!Object.hasOwn(plan,'同色'),'没有使用 HSL，请移除旧的同色备注')
  const framing=Object.hasOwn(plan,'裁剪')?cropDetails(plan.裁剪):null
  const crop=framing?.note??null
  const changed=keys.filter(k=>values[k]!==old[k]).map(k=>({name:k,from:old[k],to:values[k],note:notes.get(k)||'本版保留原片光色'}))
  const block=keep?null:format(values)
  if(block!==null){
    const checkBack=parse(block)
    check(keys.every(k=>checkBack[k]===values[k]),'重新读取参数不一致')
  }
  return {summary,revision,feedback,values,block,changed,sameColour,crop,framing}
}

function reply(doc){
  const [observation,choice,accept]=doc.summary
  const intro=observation+choice+accept
  const result=[intro]
  if(doc.block!==null){
    if(doc.revision)result.push('请回到原图，一次导入下面这整段。')
    result.push('\x60\x60\x60text\n'+doc.block+'\n\x60\x60\x60')
  }else result.push(doc.crop?'保留原片光色。':'建议保留原片。')
  if(doc.crop)result.push(doc.crop)
  return result.join('\n\n')
}

// Removing one slider at a time may expose several contributors to the same change.
// No target luminance, recommendation, scoring or addition of separate effects.
function overlaps(strip,lights){
  const out=[]
  for(const [level,region] of [[64,'暗面'],[128,'中间调'],[192,'亮面']]){
    const i=strip.levels.indexOf(level)
    const up=lights.filter(k=>strip.individual[k][i]>0)
    const down=lights.filter(k=>strip.individual[k][i]<0)
    if(up.length>=2)out.push(region+'同向提亮　'+up.join('、'))
    if(down.length>=2)out.push(region+'同向压暗　'+down.join('、'))
    if(up.length&&down.length)out.push(region+'有相反作用　'+up.join('、')+' 提亮，'+down.join('、')+' 压暗')
  }
  return out.length?['仅指基准合成灰阶。检查每项是否有独立收益。',...out]:[]
}

// Objective change log and cautions for the editor only. The grey and hue strips are
// synthetic sensitivity tests, not device results, an aesthetic score, or a recommendation.
function review(doc){
  const {values:q,changed,summary,sameColour,feedback,crop}=doc
  const out=['拟稿检查。仍需按原图复核，未验证手机效果。',...summary]
  if(feedback)out.push('本次反馈　'+feedback)
  for(const {name,from,to,note} of changed)out.push(name+' '+signed(from)+' → '+signed(to)+'　'+note)
  if(crop)out.push(crop)
  if(doc.block===null)return out.concat('保留原片光色，不发重置块。').join('\n')
  const active=keys.filter(k=>q[k])
  if(feedback){
    const retained=active.filter(k=>!changed.some(m=>m.name===k)).map(k=>k+' '+signed(q[k]))
    out.push('沿用的非零项　'+(retained.join('、')||'无'))
  }
  out.push(...effectLines(q),...reviewEvidence(q))
  const lights=[...stages.light,...stages.assist,'褪色'].filter(k=>q[k])
  if(lights.length){
    const strip=inspect(q)
    const at=[32,64,128,192,224].map(n=>strip.levels.indexOf(n))
    out.push('仅作合成灰阶检查。原值 '+at.map(i=>strip.levels[i]).join(' / ')+'，各项影响不可相加。三档模拟都可能漏掉实际变化，不能据此推算手机格数。')
    for(const [key,name] of [['mild','偏弱'],['base','基准'],['strong','偏强']]){
      out.push(name+'　'+at.map(i=>strip.peeks[key].samples[i].y).join(' / '))
    }
    for(const k of lights){
      out.push('全稿减去单关'+k+'　'+at.map(i=>signed(strip.individual[k][i])).join(' / '))
    }
    out.push(...overlaps(strip,lights))
    out.push('看一处需要改变的受光面和一处本该深的东西。亮面若无额外层次，别靠反复压高光补救。')
  }
  if(sameColour)out.push('同色与邻色　'+sameColour,colour.report(colour.diagnose(q)))
  if(active.some(k=>stages.assist.includes(k)))out.push('辅助光的实际范围未知。检查脸、衣料、灯边与背景有没有一起变白。')
  if(active.some(k=>stages.colour.includes(k)||stages.split.includes(k)||k==='光感'||stages.hsl.includes(k)))out.push('确认同一光源下的参照。灰阶看不出红裙、浅肤与背景的差异。改色后再看亮度，改光后再看颜色。')
  if(active.some(k=>stages.finish.includes(k)||k==='颗粒'||k==='色散'))out.push('灰阶与色块不验证空间和细节项。按原尺度看发丝、轮廓、角落与高反差边缘。')
  out.push('贴入段共 '+doc.block.split('\n').length+' 行。最后回到原片，核实取舍和验收点。')
  return out.join('\n')
}
function run(args,read){
  const help='node meitu-direct.cjs [--photo 原图文件 预览目录|--review|--text] [--from 同图上版.txt] [单张计划.json|-]'
  if(args.length===1&&args[0]==='--help')return help
  const rest=args.slice()
  const mode=['--photo','--review','--text'].includes(rest[0])?rest.shift():'chat'
  let photo,folder
  if(mode==='--photo'){
    photo=rest.shift()
    folder=rest.shift()
    check(photo&&folder&&!photo.startsWith('-')&&!folder.startsWith('-'),help)
  }
  let prior=null
  if(rest[0]==='--from'){
    rest.shift()
    check(rest[0]&&!rest[0].startsWith('-'),help)
    prior=read(rest.shift())
  }
  check(rest.length<=1&&(!rest.length||rest[0]==='-'||!rest[0].startsWith('-')),help)
  const input=read(!rest.length||rest[0]==='-'?0:rest[0])
  let plan
  try{plan=JSON.parse(input)}catch{throw Error('只读一份单张计划 JSON')}
  const doc=prepare(plan,prior)
  if(mode==='--text'){
    check(doc.block!==null,'保留原片，无需粘贴参数')
    return doc.block
  }
  if(mode==='--photo'){
    check(doc.framing,'请明确本图四边的裁量，或说明保留原幅的理由')
    return require('./meitu-crop.cjs').deliver(photo,folder,doc.framing).then(result=>{
      const label=doc.framing.full?'原幅缩图':'原图裁剪'
      return reply(doc)+'\n\n**构图参考**　'+label+'，未调色\n\n![构图参考]('+result.link+')'
    })
  }
  return mode==='--review'?review(doc):reply(doc)
}
module.exports={prepare,reply,review,run,cropNote,cropDetails}
if(require.main===module){
  Promise.resolve().then(()=>run(process.argv.slice(2),p=>fs.readFileSync(p,'utf8')))
    .then(text=>process.stdout.write(text+'\n'))
    .catch(e=>{console.error('未交付。'+e.message);process.exitCode=1})
}
