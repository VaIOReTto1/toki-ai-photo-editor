// Replay one record from already licensed, already decoded study bytes, supplied by the caller.
// Never loads a URL, a user photo folder, a remote answer or a fresh dataset.
'use strict'
const fs=require('node:fs'),path=require('node:path')
const assert=require('node:assert/strict')
const sharp=require('sharp')
const {hash,replay,weights}=require('../blind/replay.cjs')
const {plan,rangeLabel}=require('./develop.cjs')
const {referenceWindows}=require('../../../../sites/film-room/desk/relations.cjs')
const {locate}=require('../../../../sites/film-room/desk/inspect.cjs')
sharp.concurrency(1)
const roles=['target','reference','protect']
const round=x=>Math.round(x*1000)/1000
const lines=n=>fs.readFileSync(path.join(__dirname,n+'.jsonl'),'utf8').trim().split('\n').map(s=>JSON.parse(s))
const clean=x=>JSON.parse(JSON.stringify(x))
function match(a,b){assert.deepEqual(clean(a),clean(b))}
function stats(buf){
  const n=buf.length/3
  let light=0,span=0,rb=0,gm=0,zero=0,full=0
  for(let i=0;i<buf.length;i+=3){
    const r=buf[i],g=buf[i+1],b=buf[i+2],high=Math.max(r,g,b),low=Math.min(r,g,b)
    light+=weights[0]*r+weights[1]*g+weights[2]*b
    span+=high-low;rb+=r-b;gm+=g-(r+b)/2
    if(!low)zero++
    if(high===255)full++
  }
  return {Y:round(light/n),span:round(span/n),rb:round(rb/n),green:round(gm/n),
    zero,full,range:rangeLabel({bytes:buf}).split('/').map(Number)}
}
async function tile(bytes,raw,size=268) {
  const b=await sharp(bytes,{raw}).resize(size,size,{fit:'contain',background:'#282828'})
    .removeAlpha().raw().toBuffer()
  assert.equal(b.length,size*size*3)
  return hash(b)
}
function reconstruct(opts,bytes,raw){
  const model=plan('重算候选 '+opts.code,raw)
  match(model.recipe,opts.recipe)
  const result=replay(bytes,raw,opts.recipe)
  assert.equal(hash(result.pixels),opts.pixels)
  match(result.steps,opts.steps)
  return {pixels:result.pixels,model}
}
function small(z){
  return {Y:z.meanY,lo:z.p10,mid:z.p50,hi:z.p90,span:z.channelSpan,rb:z.redMinusBlue,green:z.greenResidual,
    gap:z.sourceBandGap,edge:z.neighborStep,full:z.any255,zero:z.any0}
}
function stripIndex(boards){
  const map=new Map()
  for(const row of boards)for(const [i,ident]of row.ids.entries()){
    const key=row.team+row.step[0]+ident
    assert(!map.has(key))
    map.set(key,row.proof[i])
  }
  return map
}
async function check(item,bytes,authorViews,locals,localViews,collect){
  assert.equal(hash(bytes),item.source,'Expected this record’s decoded RGB buffer')
  const {id,width,height,options}=item,raw={width,height,channels:3}
  const frame={data:bytes,info:raw,weights}
  const areas=Object.fromEntries(roles.map((role,i)=>[role,{rect:item.regions[i].map(x=>x/100),label:role}]))
  const meter=referenceWindows(frame,areas)
  const regional=buf=>{
    const readings=meter.read(buf)
    return {all:stats(buf),...Object.fromEntries(roles.map(r=>[r,small(readings[r])]))}
  }
  const sourceView=await tile(bytes,raw,330)
  const original=authorViews.get('a'+String(Math.ceil(Number(id.slice(1))/24)).padStart(2,'0')+'g'+id)[0]
  assert.equal(sourceView,original.tile)
  assert.equal(original.title.split(/\s+/).at(-1),rangeLabel({bytes}))
  const observations={},base={}
  for(const k of 'OAB'){
    const {pixels}=reconstruct(options[k],bytes,raw)
    if(k==='O')assert(pixels.equals(bytes))
    assert.equal(await tile(pixels,raw),item.tiles[k])
    observations[k]=regional(pixels)
    base[k]=pixels
    if(collect)collect(id,pixels,raw)
  }
  const trials={}
  for(const row of locals){
    const key=row.base,before=base[key]
    const first=localViews.get(row.team+'l'+id)[0],shown=localViews.get(row.team+'s'+id)
    assert.equal(first.tile,await tile(before,raw,330))
    assert.equal(first.title.split(/\s+/).at(-1),rangeLabel({bytes:before}))
    assert.equal(shown[0].tile,item.tiles[key])
    if(!row.attempt){
      const blank=Buffer.alloc(width*height*3,40)
      const filler=await tile(blank,raw)
      if(collect)collect(id,blank,raw)
      for(const c of shown.slice(1)){
        assert.equal(c.tile,filler);assert.equal(c.pixels,hash(blank))
      }
      continue
    }
    const {model,pixels}=reconstruct(row.attempt,bytes,raw)
    assert.equal(model.layers.length,1)
    const change=locate(frame,before,pixels,model.layers[0],areas)
    match(change.summary,row.changes)
    assert.equal(await tile(pixels,raw),shown[1].tile)
    assert.equal(hash(change.raw),shown[2].pixels)
    assert.equal(await tile(change.raw,change.info),shown[2].tile)
    if(collect){collect(id,pixels,raw);collect(id,change.raw,change.info)}
    trials[key]=regional(pixels)
  }
  return {id,counts:Object.fromEntries(meter.definition.map(r=>[r.role,r.count])),observations,trials}
}
function open(n=25,local=true,collect){
  const authors=Array.from({length:n},(_,i)=>lines('authors/'+String(i+1).padStart(2,'0'))).flat()
  const a=new Map(authors.map(z=>[z.id,z]))
  const authorViews=stripIndex(lines('boards/authors'))
  const localViews=local?stripIndex(lines('boards/local')):new Map()
  const jobs=local?Object.groupBy(lines('local'),r=>r.id):{}
  return async(id,bytes)=>{
    assert(a.has(id))
    const records=jobs[id]||[]
    if(local)assert(records.length>=1&&records.length<=3)
    return check(a.get(id),bytes,authorViews,records,localViews,collect)
  }
}
module.exports={open,stats,tile,check,stripIndex}
if(require.main===module){
  const id=process.argv[2]
  open()(id,fs.readFileSync(0)).then(r=>{
    match(r,lines('observations').find(t=>t.id===id))
    console.log(id,'RGB, parameters, display and observations match')
  }).catch(e=>{console.error(e.message);process.exitCode=1})
}
