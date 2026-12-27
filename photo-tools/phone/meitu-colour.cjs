'use strict'
// Hypothetical response on numeric colour samples, not the Meitu renderer or a camera profile.
const fs=require('node:fs')
const {parse,normalize}=require('./meitu.cjs')
const {profiles,preview,stages}=require('./meitu-preview.cjs')

// Three well-separated channel ranges + a muted ring at the same midpoint.
// Every other strong sample coincides with a colour on the synthetic device chart.
const probes=[]
for(const [band,lo,hi] of [['D',12,100],['M',44,212],['L',156,244]]){
  const mid=(hi+lo)/2
  probes.push({name:'N'+mid,band,h:null,strength:0,rgb:[mid,mid,mid]})
  for(const span of [hi-lo,20])for(let i=0;i<24;i++){
    const rgb=[0,8,16].map(s=>{
      const distance=Math.min(Math.abs(i-s),24-Math.abs(i-s))
      const ramp=Math.max(0,Math.min(1,(8-distance)/4))
      return mid+span*(ramp-.5)
    })
    probes.push({name:band+(span===20?'m':'')+'H'+i*15,band,h:i*15,strength:span,rgb})
  }
}
const raw={width:probes.length,height:1,channels:3}
const bytes=Buffer.from(probes.flatMap(p=>p.rgb))
const omit=['锐化','清晰度','颗粒','色散','暗角']
const off=(values,names)=>({...values,...Object.fromEntries(names.map(k=>[k,0]))})
const maxabs=vec=>Math.max(...vec.map(Math.abs))

function render(q,profile){
 const result=preview(bytes,raw,q,profile)
 return probes.map((_,i)=>[...result.subarray(3*i,3*i+3)])
}
function contrast(on,without){
 return on.map((rgb,i)=>{
    const delta=rgb.map((v,j)=>v-without[i][j])
    const y=delta[0]*.2126+delta[1]*.7152+delta[2]*.0722
    return {delta,peak:maxabs(delta),y:Math.round(y*100)/100+0}
 })
}
function diagnose(values){
 const original=normalize(values),q=off(original,omit)
 const active=stages.hsl.filter(k=>q[k])
 const base=render(q,'base')
 const remove=off(q,active)
 const response={base:contrast(base,render(remove,'base'))}
 for(const profile of Object.keys(profiles))if(profile!=='base'){
   response[profile]=contrast(render(q,profile),render(remove,profile))
 }
 const each=Object.fromEntries(active.map(k=>[k,contrast(base,render(off(q,[k]),'base'))]))
 return {scope:'synthetic-colour-v1',note:'离线假设。完整稿减去只关掉指定 HSL 调整的同一份稿。不能代表手机、真实材质或感知色差。',
    excluded:omit.filter(k=>original[k]),probes,base,response,each}
}
function where(rows){
 const effects=probes.map((p,i)=>({...p,...rows[i]}))
 const moved=effects.filter(t=>t.peak>0)
 const plain=effects.filter(t=>t.h===null)
 const muted=moved.filter(t=>t.strength===20)
 const mid=moved.filter(p=>p.band==='M'&&p.strength>20)
 const angles=mid.map(t=>t.h+'°('+t.peak+')').join(' ')||'无'
 return {n:moved.length,plain:Math.max(...plain.map(t=>t.peak)),muted:muted.length,angles}
}
function report(data){
 const out=['HSL 颜色检查 · 合成色块 147 个',data.note,
   '中间档浓色每 15° 取一点，括号里是 RGB 三通道绝对改变量的最大值。未改的不列。']
 if(!Object.keys(data.each).length)out.push('没有非零 HSL 项。')
 for(const [k,val] of Object.entries(data.each)){
    const z=where(val)
    out.push(k+'　'+z.angles+'　低色度样本中有 '+z.muted+'/72 处改变')
 }
 const ranges=[]
 for(const [key,name]of [['mild','较弱'],['base','基准'],['strong','较强']]){
   ranges.push(name+' '+where(data.response[key]).n+'/147')
 }
 out.push('整个 HSL 组有变化的色块　'+ranges.join('　'))
 if(data.excluded.length)out.push('本实验关闭　'+data.excluded.join('、'))
 return out.join('\n')
}
module.exports={diagnose,where,report}
if(require.main===module){
 try{
   const [file='-',flag,...rest]=process.argv.slice(2)
   if(rest.length||flag!==undefined&&flag!=='--json')throw Error('只读一份完整参数文本，可附 --json')
   const data=diagnose(parse(fs.readFileSync(file==='-'?0:file,'utf8')))
   console.log(flag?JSON.stringify(data):report(data))
 }catch(e){console.error('无法检查。'+e.message);process.exitCode=1}
}
