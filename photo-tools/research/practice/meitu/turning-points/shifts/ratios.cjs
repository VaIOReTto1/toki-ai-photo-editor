'use strict'
// Test interpolation using held values already in the project. The controls are
// observational displays, not samples from isolated app functions.
const path=require('node:path')
const fs=require('node:fs')
const assert=require('node:assert/strict')
const act=require('../../light-scenes/video/readings.json')
const summary=require('../../light-scenes/video/summary.json')
const keys=require('../../light-scenes/video/keyframes.json')
const panels=require('../../response/recordings/panels.json')

function predict(scope='adjacent'){
  assert(['all','adjacent'].includes(scope))
  const pairs=[]
  for (const [scene,s]of Object.entries(act.sources)) for(const [i,step]of panels[scene].steps.entries()){
    const [z,...w]=s.windows.filter(w=>w.step===i+1)
    if(w.length<2)continue
    assert.equal(z.value,0)
    const kf=Object.keys(keys[scene]).map(Number)
    for(let j=0;j<w.length-1;j++) for(let l=j+1;l<w.length;l++){
      if(scope==="adjacent"&&l!==j+1)continue
      const a=w[j],b=w[l]
      const action=a.value===b.value?"重复":a.value*b.value<0?"跨零":Math.abs(a.value)>Math.abs(b.value)?"回拉":"加大"
      const k=kf.filter(t=>t>z.frames[0]&&t<=b.frames.at(-1))
      const between=k.filter(t=>t>a.frames[0])
      const sparse=[a,b].some(w=>w.kind==="sample")
      const thin=[a,b,z].some(w=>(w.frames.at(-1)-w.frames[0])*5<panels[scene].fps||w.frames.length<3)
      const [start,middle,last]=[z,a,b].sort((x,y)=>x.value-y.value)
      const t=(middle.value-start.value)/(last.value-start.value)
      const res={scene,step:i+1,control:step.control,action,values:[a.value,b.value],frames:[a.frames[0],b.frames.at(-1)],k,between,thin,sparse,gap:l-j,data:[]}
      if(!same(res)){ pairs.push(res); continue }
      for(const [r,region] of s.regions.entries()){
        const ans={region,watch:step.watch.includes(region),metrics:[]}
        for(const [f,field]of act.fields.entries()){
          const noise=summary.limits[scene][r][f]
          const diff=(x,y)=>[y.middle[r][f]-x.middle[r][f],y.low[r][f]-x.high[r][f],y.high[r][f]-x.low[r][f]]
          const score=(x,y)=>x[1]>y?1:x[2]<-y?-1:0
          const stepDiff=diff(a,b),baseDiff=diff(start,last)
          const delta=[middle.middle[r][f]-(start.middle[r][f]*(1-t)+last.middle[r][f]*t),middle.low[r][f]-(start.high[r][f]*(1-t)+last.high[r][f]*t),middle.high[r][f]-(start.low[r][f]*(1-t)+last.low[r][f]*t)]
          ans.metrics.push({field,noise,m:[z.middle[r][f],a.middle[r][f],b.middle[r][f]],delta,fail:score(delta,noise),range:score(delta,0),stepDiff,change:score(stepDiff,noise),baseDiff,base:score(baseDiff,noise)})
        }
        res.data.push(ans)
      }
      pairs.push(res)
    }
  }
  return pairs
}

const same=p=>['回拉','加大'].includes(p.action)
const precise=p=>same(p)&&!p.k.length&&!p.sparse&&!p.thin
const count=(a,f)=>a.filter(f).length
const nd=n=>Math.round(n*1e4)/1e4
const interval=(v,level=0)=>v[1]>level||v[2]<-level
function aggregate(rows){
  const cases = rows.flatMap(p=>p.data)
  const out = {pairs:rows.length, steps:new Set(rows.map(p=>p.scene+'-'+p.step)).size,
    scenes:new Set(rows.map(p=>p.scene)).size, regions:cases.length, fields:{}}
  for(const [i,f] of act.fields.slice(0,5).entries()){
    const metrics = cases.map(r=>r.metrics[i])
    const usable = metrics.filter(m=>m.change&&m.base)
    const strong = metrics.filter(m=>m.base)
    const gap = metrics.filter(m=>m.change)
    const miss = metrics.filter(m=>m.fail)
    // An extra display-code margin, not a visual or statistical threshold.
    const margin = metrics.filter(m=>interval(m.delta,m.noise+1))
    out.fields[f] = {strong:strong.length, change:gap.length,
      overlap:count(metrics,m=>!m.range), beyond:miss.length,
      extraOne:margin.length, strongOnly:count(strong,m=>!m.change),
      both:usable.length, bothMiss:count(usable,m=>m.fail),
      bothExtra:count(usable,m=>interval(m.delta,m.noise+1))}
  }
  return out
}

function describe(pair){
  const {data,...short}=pair
  const differences = {}
  for(const [i,f] of act.fields.slice(0,5).entries()){
    const miss = []
    for(const r of data){
      const m=r.metrics[i]
      if(m.fail){
        miss.push({region:r.region,values:m.m,difference:m.delta.map(nd),
                   drift:m.noise,separatedAtEnds:Boolean(m.change&&m.base)})
      }
    }
    if(miss.length) differences[f]=miss
  }
  return {...short, strict:precise(pair), differences}
}

function summarize(){
  const pairs=predict('all'), close=pairs.filter(p=>p.gap===1)
  const tests=close.filter(same), clean=tests.filter(precise)
  const wider=pairs.filter(same)
  const original = summary.paths
  // Scanned in time order, including direction changes rejected from fitting.
  assert.deepEqual(close.map(p=>[p.scene,p.step,p.values,p.between]),
                   original.map(p=>[p.clip,p.step,p.values,p.keyFrames]))
  return {events:Object.fromEntries(['回拉','加大','跨零','重复'].map(a=>[a,count(close,p=>p.action===a)])),
    all:aggregate(tests), pull:aggregate(tests.filter(p=>p.action==='回拉')),
    push:aggregate(tests.filter(p=>p.action==='加大')),
    strict:aggregate(clean), strictPull:aggregate(clean.filter(p=>p.action==='回拉')),
    strictPush:aggregate(clean.filter(p=>p.action==='加大')),
    allowShortBase:aggregate(tests.filter(p=>!p.sparse&&!p.k.length)),
    alsoNonadjacent:aggregate(wider),
    alsoNonadjacentStrict:aggregate(wider.filter(precise)),
    comparisons:close.map(p=>same(p)?describe(p):{scene:p.scene,step:p.step,
      control:p.control,action:p.action,values:p.values,frames:p.frames,excluded:true})}
}

module.exports={predict,precise,same,aggregate,summarize}

if(require.main===module){
  const out=path.join(__dirname,'summary.json')
  const doc=JSON.stringify(summarize(),null,2)+'\n'
  if(process.argv[2]==='--write')fs.writeFileSync(out,doc)
  else if(process.argv[2]==='--check')assert.equal(fs.readFileSync(out,'utf8'),doc)
  else process.stdout.write(doc)
}
