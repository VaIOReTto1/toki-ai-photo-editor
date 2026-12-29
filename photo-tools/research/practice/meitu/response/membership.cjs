'use strict'
// Hold scene membership fixed on the input. Hue sectors here are diagnostic labels only.
const assert=require('node:assert/strict')
const {sample,paired}=require('./sensitivity.cjs')
const {profiles,preview}=require('../../../../phone/meitu-preview.cjs')
const fields=['红','橙','黄','绿','青','蓝','紫']
const hue=[0,30,60,120,180,240,275]
const zones=['目标较多','保护较多','两处都有','两处都少']
function member(r,g,b,c){
  const max=Math.max(r,g,b),d=max-Math.min(r,g,b)
  if(d<24)return false
  const h=60*(max===r?(g-b)/d:max===g?2+(b-r)/d:4+(r-g)/d)
  return Math.abs((h-c+540)%360-180)<15
}
function classify(inputs,angle){
  const bins=zones.map(()=>[])
  for(let i=0,k=0;i<inputs.length;i+=441,k++){
    const counts=[0,0]
    for(const [m,base] of [[0,i],[1,i+294]]){
      for(let j=base;j<base+147;j+=3)
        counts[m]+=+member(inputs[j],inputs[j+1],inputs[j+2],angle)
    }
    const [a,b]=counts
    bins[a>=5?b>=5?2:0:b>=5?1:3].push(k)
  }
  return bins
}
const med=a=>a.toSorted((a,b)=>a-b)[Math.floor((a.length-1)/2)]
function evaluate(root){
  const {inputs:o,raw}=sample(root)
  assert.equal(raw.width,147)
  const v={samples:raw.height,profiles:Object.keys(profiles),levels:[10,30,60],groups:zones,channels:[]}
  for(let c=0;c<fields.length;c++){
    const name='HSL-饱和度-'+fields[c]+'色',groups=classify(o,hue[c])
    const data={name,centre:hue[c],n:groups.map(a=>a.length),profiles:[]}
    for(const profile of v.profiles){
      const result=[]
      for(const level of v.levels){
        const A=preview(o,raw,{饱和度:level},profile)
        const B=preview(o,raw,{[name]:level},profile)
        const AB=preview(o,raw,{饱和度:level,[name]:level},profile)
        const hits=paired(o,A,B,AB)
        const orig=paired(o,o,B,B)
        result.push(groups.map(ids=>{
          if(!ids.length)return null
          const summary=[ids.map(i=>orig[i][2]),ids.map(i=>orig[i][3]),
            ids.map(i=>hits[i][4]),ids.map(i=>hits[i][5]),
            ids.map(i=>hits[i][0]),ids.map(i=>hits[i][1])]
          return summary.map(seq=>Math.round(100*med(seq))/100+0)
        }))
      }
      data.profiles.push(result)
    }
    v.channels.push(data)
  }
  return v
}
module.exports={member,classify,evaluate}
if(require.main===module){
  const [root,mode]=process.argv.slice(2)
  assert(root&&['--print','--check'].includes(mode))
  const out=evaluate(root)
  if(mode==='--print')process.stdout.write(JSON.stringify(out)+'\n')
  else {
    assert.deepEqual(out,require('./membership.json'))
    console.log('Colour coverage matches')
  }
}
