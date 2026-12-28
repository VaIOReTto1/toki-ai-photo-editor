'use strict'
// A representative actual RGB triplet at one shared coordinate. This describes a
// particular spot. Region medians have a different meaning. No photo is rendered.
const assert=require('node:assert/strict')
const {read}=require('./read.cjs')
const {lightChroma}=require('./robust.cjs')
const {coordinates}=require('./measure.cjs')
const db=require('./sources.json')

const sets=[['less','more'],['daisies'],['court'],['curtain'],['green','rose'],
  ['whiten','darken'],['neon'],['desk'],['cold','warm'],['river']]

function rgb(frame,x,y){
  const i=3*(frame.w*y+x)
  return [...frame.data.subarray(i,i+3)]
}
const median=v=>v.sort((a,b)=>a-b)[v.length>>1]

function typical(points){
  assert(points.length>0)
  const mid=points[0].p.map((_,i)=>median(points.map(row=>row.p[i])))
  const distance=row=>row.p.reduce((sum,v,i)=>sum+(v-mid[i])**2,0)
  return points.reduce((a,b)=>distance(a)<=distance(b)?a:b)
}

async function group(folder,keys){
  const trials=keys.map(k=>db.trials.find(t=>t.id===k))
  const t=trials[0]
  const frames=[]
  for(const name of [t.files[0],...trials.map(r=>r.files[1])]){
    const frame=await read(folder,name)
    assert.equal(frame.sha256,db.files[name].sha256)
    frames.push(frame)
  }
  for(const other of trials){
    assert.equal(other.files[0],t.files[0])
    for(const k of ['patches','box','omit'])assert.deepEqual(other[k],t[k])
  }
  const spots={...t.patches},rows={}
  if(t.id==='curtain')spots['近白区域']=t.box
  for(const [name,box] of Object.entries(spots)){
    const bright=name==='近白区域'
    const points=[]
    for(const [x,y] of coordinates(t,box,bright?4:2)){
      if(bright&&frames[0].y[frames[0].w*y+x]<245)continue
      const p=rgb(frames[0],x,y)
      trials.forEach(({shift:[dx,dy]},i)=>p.push(...rgb(frames[i+1],x+dx,y+dy)))
      points.push({x,y,p})
    }
    const best=typical(points)
    const colors=frames.map((_,i)=>best.p.slice(i*3,i*3+3))
    const hex=colors.map(arr=>'#'+Buffer.from(arr).toString('hex'))
    const measures=colors.map(arr=>lightChroma(arr).slice(0,2).map(k=>Math.round(k*10)/10))
    rows[name]=[points.length,best.x,best.y,hex,measures]
  }
  return {keys,rows}
}

async function sample(folder){
  const out=[]
  for(const keys of sets)out.push(await group(folder,keys))
  return out
}
module.exports={sets,typical,sample}
if(require.main===module){
  const [folder,...rest]=process.argv.slice(2)
  assert(folder&&!rest.length,'Specify a local copy of the tutorial illustrations')
  sample(folder).then(rows=>process.stdout.write('[\n'+rows.map(row=>'  '+JSON.stringify(row)).join(',\n')+'\n]\n'))
    .catch(e=>{console.error(e.message);process.exitCode=1})
}
