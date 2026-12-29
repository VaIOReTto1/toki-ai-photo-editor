'use strict'
// Produce the human-readable audit from the recorded measurements only.
const fs=require('node:fs'),path=require('node:path')
const {unit,chains,compareDrift,result,review}=require('./paths.cjs')
const panels=require('./panels.json')
const saved=require('./holds.json')
const facts=Object.fromEntries([6,8,10].map(n=>[n,require('./materials-'+n+'.json')]))
const shortNames={
  hat:['天','白衬衣','脸部','脸颊','草帽','深裤'],
  flower:['背景','花苞','左叶','暗隙','右叶','下方蓝紫花','中央蓝紫花','右侧浅花'],
  sunset:['平天','云彩','光圈','远雾','屋檐'],
  blossom:['天','花瓣','花心','叶片','枝条','掌心','指尖'],
  duo:['白裙亮褶','白裙暗边','手部','暖上衣','草地','袜鞋','路牌']
}
const label=(key,place)=>shortNames[key][Object.keys(panels[key].regions).indexOf(place)]
function tiles(n,mode='tone'){
  return Object.entries(facts[n]).flatMap(([key,seq])=>seq.flatMap(s=>s.pairs.filter(p=>p.mode===mode)
    .map(p=>({...p,key,step:s.step,control:s.control,short:s.short,id:[key,s.step,...p.zones].join('-')}))))
}
function robust(t,index=3,margin=2){
  return Math.abs(t.gap[index])>Math.max(t.shift[index],t.registration[index])+margin&&
    Math.abs(t.frameGap[index])>margin&&t.frameGap[index]*t.gap[index]>0
}
function threeSizes(){
  const all=[6,8,10].map(n=>tiles(n).filter(t=>robust(t)))
  return all[1].filter(t=>all.every(list=>list.some(r=>t.id===r.id&&r.gap[3]*t.gap[3]>0)))
}
function tileCounts(n,mode){
  const a=tiles(n,mode),b=a.filter(t=>!t.short)
  return {n:a.length,steps:new Set(a.map(t=>t.key+t.step)).size,
    y:[1,2,3,4].map(m=>a.filter(t=>robust(t,3,m)).length),
    C:a.filter(t=>robust(t,4)).length,long:b.length,longY:b.filter(t=>robust(t)).length}
}
function audit(){
  const all=Object.entries(saved).flatMap(([key,series])=>series.map(s=>({...s,key})))
  const holds=all.flatMap(s=>s.holds.map(h=>({...h,key:s.key,step:s.step})))
  const unique=x=>new Set(x).size
  const multi=all.filter(s=>unique(s.holds.map(h=>h.value))>1)
  const report={steps:all.length,holds:holds.length,ends:holds.filter(h=>h.kind.startsWith('end')).length,
    frames:unique(holds.flatMap(h=>h.frames.map(f=>h.key+'-'+f))),
    values:unique(holds.map(h=>[h.key,h.step,h.value].join('-'))),multi:multi.length,controls:unique(multi.map(s=>s.control))}
  return {report,review:review(),samples:[6,8,10].map(n=>[n,tileCounts(n,'tone'),tileCounts(n,'rgb')]),
    consistent:threeSizes().map(s=>s.id)}
}
const signed=x=>(x>0?'+':'')+String(x).replace('-','−')
const value=n=>signed(Math.round(n*1000)/1000)
const ref=(key,i)=>'[V-'+key+'-'+i+'](../observations.md#v-'+key+'-'+i+')'
const names={same:'同向',near:'回近起点',partial:'末值仍在首步一侧',cross:'末值在首步另一侧',uncertain:'步幅未分开',uncertainNet:'合计未分开'}
function render(){
  const lines=['# 同一操作内的读数与前后步骤','',
    '[怎么看](strength-and-order.md) · [公开来源](README.md) · [区域原名和位置](panels.json) · [逐段结果](holds.json)','',
    '## 读数相邻的两档','',
    '两档按数值从小到大列出。原时序列只含本步骤的非零停留段，不能拿表格行序当作拖动顺序。用既有重点区，每个区域给出两档的中位数（与本步指定起始帧比较），随后是两段范围的最小距离和同片同区同指标的换页波动上界。范围相接或重合时最小距离记零。最低间隙大于零也可能只是漂移。','',
    '| 片段 | 控件与指标 | 两档 | 原时序 | 区域　两档中位数　/　间隙　/　换页上界 |','|---|---|---|---|---|']
  for(const g of compareDrift()){
    const items=g.rows.map(r=>label(g.clip,r.place)+'　'+value(r.x[0])+'，'+value(r.y[0])+' / '+r.gap+' / '+r.upper)
    lines.push('| '+[ref(g.clip,g.step),g.control+' '+unit[g.dim],signed(g.a)+'，'+signed(g.b),
      g.trace.map(signed).join(' → ')+(g.steps.length?'':'（隔段）'),items.join('<br>')].join(' | ')+' |')
  }
  for(const n of [2,3]){
    lines.push('','## 连续'+(n===2?'两':'三')+'步','',
      '分开列每一步相对自己起点的亮度变化、衔接漂移和首尾净变化。亮度判读含段内范围与衔接变化，保留一单位余量。C 以区域均色的最大与最小通道之差计算。控件名后的数值仅供回查录屏，智能补光是档位。','')
    for(const g of chains(n)){
      const setting=g.controls.map((c,i)=>c+(c==='智能补光'?'第二档':signed(g.settings[i]))).join(' → ')
      lines.push('### '+g.key+' '+g.first+'–'+(g.first+n-1),'',ref(g.key,g.first)+'　'+setting+(g.short?'　含较短起点':''),'',
        '| 位置 | 各步 ΔY′ | 中间衔接 ΔY′ | 首尾 ΔY′ | 首尾 ΔC | 亮度判读 |','|---|---:|---:|---:|---:|---|')
      for(const r of g.rows){
        const [y,c]=r.measures
        lines.push('| '+[label(g.key,r.place),y.own.map(t=>value(t.delta)).join('，'),
           y.panel.map(t=>value(t.delta)).join('，'),value(y.net.delta),value(c.net.delta),names[result(y.deltas,y.net)]].join(' | ')+' |')
      }
      lines.push('')
    }
  }
  return lines.join('\n')
}
module.exports={tiles,robust,threeSizes,tileCounts,audit,render}
if(require.main===module){
  const arg=process.argv[2]
  if(arg==='--write'||arg==='--check'){
    const file=path.join(__dirname,'path-index.md')
    if(arg==='--write')fs.writeFileSync(file,render())
    else if(fs.readFileSync(file,'utf8')!==render())throw Error('Review changes, then regenerate path-index.md')
  }else if(arg!==undefined)throw Error('Use --write or --check')
  console.log(JSON.stringify(audit()))
}
