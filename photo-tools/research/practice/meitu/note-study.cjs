'use strict'
// Two *partial* sets of sliders from credited reprints. There is no filter
// simulation, live API, image export, preference label, or auto-selection here.
const assert = require('node:assert/strict')
const stock = require('./lightroom/stock.cjs')
const {meter, small} = require('./evidence.cjs')
const {windows} = require('../../../../sites/film-room/desk/relations.cjs')
const {preview, profiles} = require('../../../phone/meitu-preview.cjs')

const trials = {
  street: {亮度:10, 对比度:20, 高光:-20, 饱和度:5, 色温:20},
  spring: {亮度:21, 暗部:20, 清晰度:31}
}
const groups = ['portrait','scene','mobile']
const light = 0, redBlue = 2, step = 5
const target = 0, guard = 2
// Recorded means have three decimals. Keep half-thousandth median ties
// independent of the order in which the two region errors were added.
const round = n => {
  const x=1000*n
  return Math.round(x+4*Number.EPSILON*Math.abs(x))/1000 + 0
}
function median(a) {
  assert(a.length && a.every(Number.isFinite))
  const b = [...a].sort((x,y)=>x-y)
  return round((b[(b.length-1)>>1]+b[b.length>>1])/2)
}
function separate(a,b) {
  for (const box of [a,b]) {
    assert(['x1','x2','y1','y2'].every(k=>Number.isInteger(box[k])))
    assert(box.x2>box.x1 && box.y2>box.y1)
  }
  return a.x2<=b.x1 || b.x2<=a.x1 || a.y2<=b.y1 || b.y2<=a.y1
}
function direction(n) {
  return n>1 ? 'up' : n< -1 ? 'down' : 'small'
}
function compare(v,base,role,metric) {
  return round(v[role][metric]-base[role][metric])
}
function read(root, row) {
  const id=row.id, cell=stock.pad(row.cell)
  const author=stock.lines('authors/'+cell).find(r=>r.id===id)
  const history=stock.lines('reference/'+cell).find(r=>r.id===id)
  const src=stock.loadCache(root,row)
  assert.equal(history.source,row.pixels)
  assert.equal(author.options.O.pixels,row.pixels)
  assert.deepEqual([author.width,author.height],[src.raw.width,src.raw.height])
  const probe=meter(src,author.boxes)
  const O=small(probe.source)
  const boxes=windows(Object.fromEntries(probe.definition.map(a=>[a.role,a])),src.raw.width,src.raw.height)
  const data={id,group:row.group,O,apart:separate(boxes[target],boxes[guard])}
  if(history.status==='pass'){
    assert.deepEqual(history.regions.new.O,O)
    data.ref=history.reference.areas
    data.personal=history.regions.new.Q
  }
  const measure=(q,mode)=>small(probe.read(preview(src.bytes,src.raw,q,mode)))
  for (const [name,values] of Object.entries(trials)) {
    const versions=data[name]={}
    for(const mode of Object.keys(profiles)){
      versions[mode]=measure(values,mode)
    }
    for(const k of Object.keys(values))versions[k]=measure({...values,[k]:0},'base')
  }
  return data
}
const count=(rows,test)=>rows.filter(test).length
function summarize(rows, name){
  const paired=rows.filter(r=>r.ref)
  const apart=paired.filter(r=>r.apart)
  const effect=(r,k,role=target,metric=light)=>compare(r[name].base,k==='O'?r.O:r[name][k],role,metric)
  const components={}
  for(const k of ['O',...Object.keys(trials[name])]){
    const y=rows.map(r=>effect(r,k))
    const metrics=idx=>rows.map(r=>effect(r,k,target,idx))
    components[k]={
      up:count(y,v=>direction(v)==='up'),down:count(y,v=>direction(v)==='down'),
      small:count(y,v=>direction(v)==='small'),
      targetY:median(y),protectY:median(rows.map(r=>effect(r,k,guard))),
      targetRB:median(metrics(redBlue)),targetEdge:median(metrics(step))
    }
  }
  function refDistance(key){
    const report={}
    for(const [label,set] of [['matched',paired],['apart',apart]]){
      const distances=set.map(r=>{
        const im=key==='O'||key==='personal'?r[key]:r[name][key]
        return [target,guard].map(role=>{
          const error=Math.abs(compare(im,r.ref,role,light))
          const before=Math.abs(compare(r.O,r.ref,role,light))
          const rb=Math.abs(compare(im,r.ref,role,redBlue))
          const originalRB=Math.abs(compare(r.O,r.ref,role,redBlue))
          return {error,delta:round(error-before),deltaRB:round(rb-originalRB)}
        })
      })
      const both=distances.map(d=>(Math.round(1000*d[0].error)+Math.round(1000*d[1].error))/2000)
      report[label]={
        n:set.length,medianPairError:both.length?median(both):null,
        bothCloser:count(distances,([t,p])=>t.delta< -1&&p.delta< -1),
        bothFarther:count(distances,([t,p])=>t.delta>1&&p.delta>1),
        targetCloserGuardFarther:count(distances,([t,p])=>t.delta< -1&&p.delta>1),
        bothRBCloser:count(distances,d=>d.every(p=>p.deltaRB< -1)),
        bothRBFarther:count(distances,d=>d.every(p=>p.deltaRB>1)),
        bothYCloserRBFarther:count(distances,d=>d.every(p=>p.delta< -1&&p.deltaRB>1))
      }
    }
    return report
  }
  return {
    count:rows.length,
    components,
    profiles:Object.fromEntries(Object.keys(profiles).map(mode=>{
      const shift=(r,role)=>compare(r[name][mode],r.O,role,light)
      return [mode,{targetY:median(rows.map(r=>shift(r,target))),
        protectY:median(rows.map(r=>shift(r,guard))),
        bothUp:count(rows,r=>shift(r,target)>1 && shift(r,guard)>1)}]
    })),
    distances:Object.fromEntries(['O','personal','base',...Object.keys(trials[name])]
      .map(key=>[key,refDistance(key)]))
  }
}
function report(rows) {
  assert.equal(new Set(rows.map(r=>r.id)).size,300)
  const summary={trials,unaligned:rows.filter(r=>!r.ref).map(r=>r.id)}
  assert.equal(summary.unaligned.length,2)
  for(const group of groups){
    const part=rows.filter(r=>r.group===group)
    assert.equal(part.length,100)
    summary[group]=Object.fromEntries(Object.keys(trials).map(k=>[k,summarize(part,k)]))
  }
  // Pre-existing teaching cases, including actual counterexamples. No new votes.
  summary.examples={}
  for(const id of ['L008','L042','L046','L082','L108','L201','L222','L223']){
    const r=rows.find(x=>x.id===id)
    const pair=areas=>[areas[target][light],areas[guard][light]]
    const rb=areas=>[areas[target][redBlue],areas[guard][redBlue]]
    const result={source:pair(r.O),apart:r.apart,reference:pair(r.ref),
      redMinusBlue:{source:rb(r.O),reference:rb(r.ref),street:rb(r.street.base),
        noWarmth:rb(r.street.色温),spring:rb(r.spring.base)}}
    for(const k of Object.keys(trials)){
      result[k]=Object.fromEntries(Object.entries(r[k]).map(([key,v])=>[key,pair(v)]))
    }
    summary.examples[id]=result
  }
  return summary
}
function run(root) {
  const table=stock.table()
  assert.equal(new Set(table.map(t=>t.grid)).size,300)
  const rows=table.map(r=>read(root,r))
  return {summary:report(rows),rows}
}
module.exports={trials,compare,median,separate,direction,summarize,report,run}
if(require.main===module){
  const [root,mode,...other]=process.argv.slice(2)
  assert(root&&(!mode||mode==='--rows')&&!other.length,'Pass a local research cache directory and optionally --rows')
  const result=run(root)
  console.log(JSON.stringify(mode?result:result.summary,null,mode?0:2))
}
