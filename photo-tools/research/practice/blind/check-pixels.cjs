// Check all retained and rejected recipes against an authorised RGB input supplied over stdin.
// Never fetch or persist any image. Intentionally fail on a different resize or colour space.
const assert = require('node:assert/strict')
const fs = require('node:fs')
const path = require('node:path')
const {hash,weights,makeMask,replay}=require('./replay.cjs')
const {compile}=require('../../../../sites/film-room/desk/proof.cjs')
const {locate}=require('../../../../sites/film-room/desk/inspect.cjs')
const {referenceWindows,movement}=require('../../../../sites/film-room/desk/relations.cjs')
const roles=['target','reference','protect']
const equal=(a,b)=>assert.deepEqual(JSON.parse(JSON.stringify(a)),b)

function quant(data) {
  const hist=new Uint32Array(256)
  for(let i=0;i<data.length;i+=3)
    hist[Math.round(weights[0]*data[i]+weights[1]*data[i+1]+weights[2]*data[i+2])]++
  return [.05,.5,.95].map(p=>{
    const n=p*data.length/3
    let at=0
    for(let c=0;c<256;c++)if((at+=hist[c])>=n)return c
    throw new Error('Empty input')
  }).join('/')
}
function check(row,data) {
  assert.equal(hash(data),row.source,'Expected the original encoded RGB, same dimensions and decode')
  const info={width:row.width,height:row.height,channels:3}
  const frame={data,info,weights}
  const regions=Object.fromEntries(roles.map((k,i)=>[k,{label:k,rect:row.regions[i]}]))
  const meter=referenceWindows(frame,regions)
  let attempts=0,steps=0
  function inspect(option) {
    const v=replay(data,info,option.recipe)
    attempts++
    steps+=v.steps.length
    equal(v.steps.map(({index,input,pixels,impact:z,gamut,below,above})=>({
      n:index,from:input,pixels,changed:z.changed,avgY:z.avgYOnChanged,new255:z.newMaxPixels,
      new0:z.newMinPixels,nearWhite:z.enteredNearWhite,nearBlack:z.enteredNearBlack,gamut,below,above
    })),option.steps)
    assert.equal(hash(v.pixels),option.pixels)
    return v.pixels
  }
  const seen={}
  const readings=row.options.map(o=>{
    for(const q of o.aliases||[])inspect(q)
    const buf=seen[o.label]=inspect(o)
    const t=o.steps.at(-1)
    const sample={label:o.label,percentiles:quant(buf),hi:t.new255,lo:t.new0}
    if(row.mode==='U'){
      const m=meter.read(buf)
      sample.regions=Object.fromEntries(roles.map(k=>{
        const v=m[k]
        return [k[0].toUpperCase(),[v.meanY,v.sourceBandGap,v.redMinusBlue,v.channelSpan]]
      }))
    }
    return sample
  })
  equal(readings,row.initial.readings)
  const t=row.trial
  if(t.attempt){
    const before=seen[t.base]
    const after=seen.L=inspect(t.attempt)
    const z=t.attempt.recipe.layers[0]
    const layer={...compile(z,true),mask:makeMask(z.mask,info),mix:z.mix??1,range:z.range,hue:z.hue}
    const stats=locate(frame,before,after,layer,regions).summary
    equal({center:stats.centerPercent,changed:stats.changed,peak:stats.peak,
      selected:stats.selected,spatial:stats.spatial,windows:roles.map(k=>{
        const v=stats.areas[k]
        return [v.count,v.changed,v.peak]
      })},t.coverage)
    if(row.mode==='U'){
      const diff=movement(meter.read(before),meter.read(after))
      equal(roles.map(k=>diff[k].meanY),t.localDeltaY)
    }
  }
  assert.equal(hash(seen[row.initial.pick]),row.initial.pixels)
  assert.equal(hash(seen[row.final.from]),row.final.pixels)
  return {id:row.id,mode:row.mode,attempts,steps,pixels:row.final.pixels}
}
function match(id) {
  assert(/^T[0-9]{3}$/.test(id) && +id.slice(1)>=1 && +id.slice(1)<=300,'Expected T001 to T300')
  const name=String(Math.ceil(+id.slice(1)/30)).padStart(2,'0')+'.jsonl'
  const file=path.join(__dirname,'entries',name)
  const entries=fs.readFileSync(file,'utf8').trim().split('\n').map(s=>JSON.parse(s)).filter(r=>r.id===id)
  assert.deepEqual(entries.map(r=>r.mode),['B','U'])
  return entries
}
module.exports={check,match}
if(require.main===module) {
  const pair=match(process.argv[2])
  const buf=fs.readFileSync(0)
  for(const r of pair)console.log(JSON.stringify(check(r,buf)))
}
