'use strict'
// Synthetic neutral strip, for examining the effect of one complete proposal with no input photo.
const fs=require('node:fs')
const {parse,normalize}=require('./meitu.cjs')
const {preview,profiles,stages}=require('./meitu-preview.cjs')
const raw={width:256,height:1,channels:3}
const ramp=Buffer.from(Array.from({length:256*3},(_,i)=>Math.floor(i/3)))
const levels=[16,32,64,96,128,160,192,224,240]
const round=x=>Math.round(x*100)/100+0
const nontone=['颗粒','色散','锐化','清晰度','暗角']
const switchOff=(q,names)=>({...q,...Object.fromEntries(names.map(k=>[k,0]))})
function greyStrip(values,profile){
 const q=switchOff(values,nontone)
 const b=preview(ramp,raw,q,profile)
 return levels.map(i=>{
  const [r,g,b1]=b.subarray(i*3,i*3+3)
  return {in:i,rgb:[r,g,b1],y:round(.2126*r+.7152*g+.0722*b1)}
 })
}
function stepChanges(a,b){return a.map((r,i)=>round(r.y-b[i].y))}
function inspect(values){
 const q=normalize(values),inputs=levels.map(y=>({y}))
 const peeks=Object.fromEntries(Object.keys(profiles).map(profile=>{
    const samples=greyStrip(q,profile)
    const delta=stepChanges(samples,inputs)
    const separation=samples.slice(1).map((r,i)=>round(r.y-samples[i].y))
    return [profile,{samples,delta,separation}]
 }))
 const groups={allAssist:stages.assist,exposure:['亮度','曝光'],shade:['暗部'],high:['高光']}
 const active=Object.keys(q).filter(k=>q[k]&&!nontone.includes(k)&&!k.startsWith('HSL-'))
 function effect(names){return stepChanges(peeks.base.samples,greyStrip(switchOff(q,names),'base'))}
 const without=Object.fromEntries(Object.entries(groups).map(([k,g])=>[k,effect(g)]))
 const individual=Object.fromEntries(active.map(k=>[k,effect([k])]))
 return {scope:'synthetic-neutral-v1',note:'仅对合成中性灰阶使用本地响应假设，不能直接预测照片效果。',
       levels,peeks,without,individual,
       excluded:Object.keys(q).filter(k=>q[k]&&(nontone.includes(k)||k.startsWith('HSL-')))}
}
function concise(d){
 const lines=['合成灰阶 · 离线模型，未连接美图','输入           '+d.levels.join(' ')]
 const signed=values=>values.map(x=>x>0?'+'+x:String(x)).join(' ')
 for(const [k,t] of Object.entries(d.peeks)){
  lines.push(k.padEnd(14)+t.samples.map(r=>r.y).join(' '))
 }
 lines.push('以下为完整方案减去关掉该项的亮度，不能相加。')
 for(const [k,v]of Object.entries(d.individual))lines.push(k+'  '+signed(v))
 lines.push('辅助光线合计  '+signed(d.without.allAssist))
 if(d.excluded.length)lines.push('需用实图另查  '+d.excluded.join('、'))
 return lines.join('\n')
}
module.exports={inspect,greyStrip,levels,concise}
if(require.main===module){
 try{
   const [p='-',flag,...rest]=process.argv.slice(2)
   if(rest.length||flag&&flag!=='--json')throw Error('请按说明传入一份文本')
   const doc=parse(fs.readFileSync(p==='-'?0:p,'utf8'))
   const d=inspect(doc)
   console.log(flag?JSON.stringify(d):concise(d))
 }catch(e){console.error('无法核对。'+e.message);process.exitCode=1}
}
