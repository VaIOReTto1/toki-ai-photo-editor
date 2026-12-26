// Numeric test chart only. Not a calibration target from any phone or photograph.
'use strict'
const {withStudio,stamp} = require('./studio.cjs')
const assert=require('node:assert/strict')
const {fields}=require('./settings.cjs')

function chart(w=512,h=192) {
  const raw=Buffer.alloc(w*h*3)
  for(let y=0;y<h;y++)for(let x=0;x<w;x++) {
    const p=Math.floor(x*256/w)
    let row
    if(y<h/2)row=[p,p,p]
    else if(y<h*.75)row=[[174,121,98],[155,143,168],[99,158,78],[177,88,41],[55,114,166],[68,96,77],[134,134,134],[227,223,213]][p>>>5]
    else {
      const t=(x%128<64?109:149)+((x*7+3*y*y)%13-6)
      row=[t,t,t]
    }
    raw.set(row,(y*w+x)*3)
  }
  return {raw,w,h}
}
function inspect(a,b,w,h) {
  let changed=0,max=0,total=0
  for(let i=0;i<b.length;i+=3){
    let d=0
    for(let k=0;k<3;k++){
      const v=Math.abs(b[i+k]-a[i+k])
      d=Math.max(d,v)
      total+=v
    }
    if(d)changed++
    max=Math.max(max,d)
  }
  function sample(x,y=42){
    const pos=3*(y*w+2*x)
    return [...b.subarray(pos,pos+3)]
  }
  assert.equal(w,512)
  const ramp=Array.from({length:256},(_,i)=>sample(i)[1])
  let reverse=0,drop=0,peak=0
  for(let i=1;i<256;i++) {
    if(ramp[i]<ramp[i-1])reverse++
    peak=Math.max(peak,ramp[i-1])
    drop=Math.max(drop,peak-ramp[i])
  }
  const avg=(n,s)=>Math.round(n/s*1000)/1000
  let v=0,edge=0,n=0
  for(let y=155;y<182;y++){
    for(let x=138;x<175;x++){const i=3*(y*w+x);v+=Math.abs(b[i+3]-b[i]);n++}
    edge+=Math.abs(b[3*(y*w+192)]-b[3*(y*w+191)])
  }
  return {changed,meanAbs:avg(total,b.length),max,
    grey:[16,48,96,128,180,220,245,255].map(i=>ramp[i]),
    grey128:sample(128),earth:sample(16,120),muted:sample(48,120),
    edge:avg(edge,27),grain:avg(v,n),reverse,drop}
}
async function run(){
  return withStudio(async({session,env})=>{
    const {raw,w,h}=chart()
    const render=await session(raw,w,h)
    const cases=[['zero',{}]]
    for(const field of fields)cases.push([field,{[field]:field==='light.exposure'?.35:32}])
    cases.push(['highlightsMinus',{'light.highlights':-40}],
      ['stack',{'light.highlights':-40,'light.brilliance':32,'light.shadows':40}],
      ['relaxed',{'light.highlights':-7,'light.brilliance':14,'light.shadows':24}],
      ['cornersMinus',{'effects.vignette':-32}],['repeat',{}])
    const stats={}
    for(const [key,s] of cases){
      const {rgb,effective}=await render(s)
      const metrics=inspect(raw,rgb,w,h)
      stats[key]={settings:s,effective,output:stamp(rgb),...metrics}
      if(key==='zero'||key==='repeat')assert.equal(metrics.max,0)
      else assert.ok(metrics.changed>0,key)
    }
    assert.equal(stats.zero.output,stats.repeat.output)
    assert.ok(stats.highlightsMinus.grey[6]<stats.zero.grey[6])
    assert.ok(stats['light.shadows'].grey[1]>stats.zero.grey[1])
    assert.ok(stats['light.blackPoint'].grey[1]<stats.zero.grey[1])
    assert.ok(stats.cornersMinus.grey.at(-1)<stats.zero.grey.at(-1))
    assert.ok(stats['effects.vignette'].grey[0]>stats.zero.grey[0])
    return {env,w,h,chart:stamp(raw),hardwareReference:false,stats}
  })
}
module.exports={chart,fields,inspect,run}
if(require.main===module)run().then(out=>console.log(JSON.stringify(out,null,2))).catch(e=>{console.error(e);process.exitCode=1})
