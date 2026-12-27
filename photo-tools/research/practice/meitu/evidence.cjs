'use strict'
// Read-only diagnostics on a decoded research thumbnail. No grades or automatic decisions.
const assert=require('node:assert/strict')
const {referenceWindows}=require('../../../../sites/film-room/desk/relations.cjs')
const {hash,weights}=require('../blind/replay.cjs')
const {getVersion,table,lines,loadCache,pad}=require('./stock.cjs')
const {format,fromCode}=require('../../../phone/meitu.cjs')
const {preview,profiles,stages}=require('../../../phone/meitu-preview.cjs')
const roles=['target','reference','protect']
// Canonicalise -0 to 0 at the precision that can be retained in JSON.
const round=v=>Math.round(v*1000)/1000+0
// Counts (not percentages). Dark and light memberships and their gap are frozen on the input.
function meter(src,boxes){
  const regions=Object.fromEntries(roles.map((k,i)=>[k,{label:k,rect:boxes[i].map(n=>n/100)}]))
  return referenceWindows({info:src.raw,data:src.bytes,weights},regions)
}
function small(regional) {
  return roles.map(k=>{
    const r=regional[k]
    return [r.meanY,r.sourceBandGap,r.redMinusBlue,r.channelSpan,r.greenResidual,r.neighborStep,r.any0,r.any255]
      .map(v=>v===0?0:v)
  })
}
function impact(source,output) {
  assert.equal(source.length,output.length)
  let up=0,down=0,change=0,shift=0,avg=0,shadow=0,high=0
  let newFull=0,newBlack=0,whites=0,blacks=0,atTop=0,atBottom=0
  const hist=new Uint32Array(511),N=source.length/3
  for(let j=0;j<source.length;j+=3){
    const r=source[j],g=source[j+1],b=source[j+2],R=output[j],G=output[j+1],B=output[j+2]
    const Y=r*.2126+g*.7152+b*.0722,T=R*.2126+G*.7152+B*.0722,d=T-Y
    up+=+(d>.5);down+=+(d<-.5)
    change+=+(r!==R||g!==G||b!==B)
    shift+=d;avg+=Math.abs(d)
    hist[255+Math.round(d)]++
    if(Y<64){shadow+=d;blacks++}
    if(Y>=192){high+=d;whites++}
    const oldHi=Math.max(r,g,b),oldLo=Math.min(r,g,b)
    const newHi=Math.max(R,G,B),newLo=Math.min(R,G,B)
    newFull+=+(oldHi<255&&newHi===255)
    newBlack+=+(oldLo>0&&newLo===0)
    atTop+=+(oldHi<250&&newHi>=250)
    atBottom+=+(oldLo>5&&newLo<=5)
  }
  function quantile(p){
    let sum=0
    for(let i=0;i<hist.length;i++)if((sum+=hist[i])>=N*p)return i-255
    throw Error('empty histogram')
  }
  return {n:N,change,up,down,shift:round(shift/N),abs:round(avg/N),
    p:[quantile(.05),quantile(.5),quantile(.95)],shadows:blacks?round(shadow/blacks):null,
    lights:whites?round(high/whites):null,newFull,newBlack,atTop,atBottom}
}
function lightSources(v){
  return ['亮度','曝光','光感','暗部','智能补光','自然光','弱光','逆光'].filter(k=>v[k]>0)
}
function observe(row,src,author){
  const probe=meter(src,author.boxes),ref=small(probe.source)
  const out={id:row.id,n:probe.definition.map(x=>x.count),source:ref}
  for(const key of ['M','N']){
    const {code,pixels}=author.options[key],q=fromCode(code)
    const record=out[key]={lights:lightSources(q),text:hash(Buffer.from(format(q)))}
    for(const p of Object.keys(profiles)){
       const v=getVersion(src,row,author,key,p)
       const d=hash(v.bytes)
       if(p==='base')assert.equal(d,pixels)
       record[p]={pixels:d,areas:small(probe.read(v.bytes)),all:impact(src.bytes,v.bytes)}
    }
  }
  if(row.wave==='paired'){
    const v=getVersion(src,row,author,'P')
    out.P={pixels:hash(v.bytes),areas:small(probe.read(v.bytes)),all:impact(src.bytes,v.bytes)}
  }
  return out
}
function isolate(src,author,key,detail=false) {
  assert(['M','N'].includes(key))
  const q=fromCode(author.options[key].code),probe=meter(src,author.boxes)
  const base=preview(src.bytes,src.raw,q)
  assert.equal(hash(base),author.options[key].pixels)
  const logs=[]
  let accumulated={},before=src.bytes
  for(const [group,names] of Object.entries(stages)){
    const active=names.filter(k=>q[k])
    if(!active.length)continue
    for(const subset of detail?active.map(k=>[k]):[active]){
      const settings=Object.fromEntries(subset.map(k=>[k,q[k]]))
      const removed={...q}
      for(const k of subset)removed[k]=0
      const afterOff=preview(src.bytes,src.raw,removed)
      accumulated={...accumulated,...settings}
      const applied=preview(src.bytes,src.raw,accumulated)
      logs.push({group,settings,prior:hash(before),applied:hash(applied),without:hash(afterOff),
        addition:impact(before,applied),marginal:impact(afterOff,base),
        areas:small(probe.read(applied)),offAreas:small(probe.read(afterOff))})
      before=applied
    }
  }
  assert.deepEqual(base,before)
  return {id:author.id,key,source:hash(src.bytes),pixels:hash(base),areas:small(probe.source),logs}
}
module.exports={observe,meter,impact,isolate,lightSources,small}
if(require.main===module){
  const [root,id,mode='M',flag]=process.argv.slice(2)
  const row=table().find(q=>q.id===id)
  assert(row&&root&&['M','N'].includes(mode))
  const author=lines('authors/'+pad(row.cell)).find(x=>x.id===id)
  const src=loadCache(root,row)
  console.log(JSON.stringify(isolate(src,author,mode,flag==='--individual'),null,2))
}
