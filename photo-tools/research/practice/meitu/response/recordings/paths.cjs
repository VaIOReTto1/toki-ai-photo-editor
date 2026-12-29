'use strict'
// These are measured, history-dependent screenshot differences. No value fitting, image
// creation, or inference about a change that has no observed starting and ending state.
const assert=require('node:assert/strict')
const panels=require('./panels.json')
const saved=require('./holds.json')
const valid=(q,n)=>Array.isArray(q)&&q.length===n&&q.every(Number.isFinite)
const uniq=x=>[...new Set(x)]
const med=list=>{
  const x=list.slice().sort((a,b)=>a-b),j=x.length>>1
  return (x[j]+x[(x.length-1)>>1])/2
}
const unit=['Y′','C','R−B','G−(R+B)/2']
const indices={'色温':2,'色调':3,'色调分离-高光-蓝色':2,'饱和度':1}
const q3=x=>Number(x.toFixed(3))
function bounds(items){
  assert(items.length)
  return [med(items.map(r=>r[0])),Math.min(...items.map(r=>r[1])),Math.max(...items.map(r=>r[2]))]
}
function distance(a,b){
  return {delta:q3(b[0]-a[0]),low:q3(b[1]-a[2]),high:q3(b[2]-a[1])}
}
function sign({low,high},margin){
  return low>margin?1:high< -margin?-1:0
}
function minimum({low,high}){
  return Math.max(0,low,-high)
}
function increments(doc=saved,full=false){
  const groups=[]
  for(const [clip,series] of Object.entries(doc))for(const s of series){
    const step=panels[clip].steps[s.step-1]
    const zones=full?Object.keys(s.base):step.watch
    const dim=indices[step.control]??0
    const values=uniq(s.holds.map(a=>a.value)).sort((a,b)=>a-b)
    for(let i=1;i<values.length;i++){
      const a=values[i-1],b=values[i]
      const rows=zones.map(place=>{
        const sample=n=>bounds(s.holds.filter(t=>t.value===n).map(h=>h.regions[place][dim]))
        const x=sample(a),y=sample(b),d=distance(x,y)
        return {place,x,y,d,drift:q3(Math.max(x[2]-x[1],y[2]-y[1]))}
      })
      const trace=s.holds.map(t=>t.value)
      const steps=trace.slice(1).flatMap((v,j)=>v===b&&trace[j]===a?[1]:v===a&&trace[j]===b?[-1]:[])
      groups.push({clip,step:s.step,control:step.control,dim,a,b,span:b-a,same:a*b>0,trace,steps,rows})
    }
  }
  return groups
}
function summary(groups){
  const collect=sample=>{
    const items=sample.flatMap(r=>r.rows)
    return {pairs:sample.length,n:items.length,overlap:items.filter(t=>minimum(t.d)===0).length,
      gaps:[.25,.5,1,2].map(u=>items.filter(t=>minimum(t.d)>u).length),drift:items.filter(t=>t.drift>1).length}
  }
  return {small:collect(groups.filter(t=>t.span<=3)),
    smallY:collect(groups.filter(t=>t.span<=3&&!t.dim)),
    larger:collect(groups.filter(t=>t.span>3&&t.same)),
    across:collect(groups.filter(t=>!t.same))}
}
const absolute=(anchor,row)=>{
  assert(valid(row,5)&&Number.isFinite(anchor))
  return row.slice(0,3).map(t=>t+anchor)
}
function result(ds,net,margin=1){
  const signs=ds.map(d=>sign(d,margin))
  if(signs.includes(0))return 'uncertain'
  if(uniq(signs).length===1)return 'same'
  if(net.low>=-margin&&net.high<=margin)return 'near'
  if(sign(net,margin)===0)return 'uncertainNet'
  return sign(net,margin)===signs[0]?'partial':'cross'
}
// Consecutive operations require an actual held endpoint. Exclude texture operations from
// this study of light and colour, and the flower switch after reopening the colour panel.
function chains(length=2,{doc=saved,strict=false,fieldOnly=false}={}){
  assert([2,3].includes(length))
  const out=[]
  for(const [key,p] of Object.entries(panels)){
    const series=doc[key]||[]
    for(let i=0;i+length<=p.steps.length;i++){
      const part=p.steps.slice(i,i+length)
      if(part.some(t=>t.lastReading!=='held'||['锐化','结构','清晰度'].includes(t.control)))continue
      if(fieldOnly&&part.some(t=>t.control==='色调分离-高光-蓝色'))continue
      if(key==='flower'&&i<8&&i+length>8)continue
      const short=part.some(s=>s.startSamples.length<3||(Math.max(...s.startSamples)-Math.min(...s.startSamples))*5<p.fps)
      if(strict&&short)continue
      const obs=part.map((s,j)=>series.find(z=>z.step===i+j+1))
      assert(obs.every((s,j)=>s?.control===part[j].control))
      const views=obs.map(s=>{
        const held=s.holds.filter(t=>['end','endFull'].includes(t.kind))
        assert.equal(held.length,1)
        return held[0]
      })
      const zones=Object.keys(p.regions)
      const rows=zones.map(place=>{
        const measures=unit.map((unused,dim)=>{
          const pts=obs.map((s,j)=>{
            const a=s.anchor[place][dim]
            return {base:absolute(a,s.base[place][dim]),end:absolute(a,views[j].regions[place][dim])}
          })
          // Keep the medians of the two actual endpoints. Include observed panel-switch
          // variation at internal boundaries without manufacturing a zero-drift jump.
          const points=[pts[0].base,...pts.map((t,j)=>{
            const next=pts[j+1]
            return next?[t.end[0],Math.min(t.end[1],next.base[1]),Math.max(t.end[2],next.base[2])]:t.end
          })]
          const deltas=points.slice(1).map((v,i)=>distance(points[i],v))
          const net=distance(points[0],points.at(-1))
          return {deltas,net,own:pts.map(t=>distance(t.base,t.end)),panel:pts.slice(1).map((t,i)=>distance(pts[i].end,t.base))}
        })
        return {place,measures}
      })
      out.push({key,first:i+1,controls:part.map(v=>v.control),settings:views.map(v=>v.value),short,rows})
    }
  }
  return out
}
function classify(conditions,dim=0,margin=1){
  const places=conditions.flatMap(g=>g.rows.map(r=>r.measures[dim]))
  return places.reduce((summary,v)=>{
    summary[result(v.deltas,v.net,margin)]++
    return summary
  },{groups:conditions.length,n:places.length,same:0,near:0,partial:0,cross:0,uncertain:0,uncertainNet:0})
}
// Reference drift from disjoint handovers only. When several HSL dimensions
// are on the same colour panel, a sample may literally be the same video frame.
function handovers(){
  const pool={},usable=[],shared=[],samePanel=[]
  for(const t of chains()){
    const s=panels[t.key].steps
    const a=s[t.first-1],b=s[t.first],name=t.key+'-'+t.first
    if(a.endSamples.some(z=>b.startSamples.includes(z))){shared.push(name);continue}
    if(a.control.startsWith('HSL-')&&b.control.startsWith('HSL-')&&
      a.control.split('-').at(-1)===b.control.split('-').at(-1)){samePanel.push(name);continue}
    usable.push(t)
    const clip=pool[t.key]??={}
    for(const row of t.rows){
      const place=clip[row.place]??=unit.map(()=>[])
      row.measures.forEach((v,i)=>{
        const h=v.panel[0]
        place[i].push(Math.max(Math.abs(h.low),Math.abs(h.high)))
      })
    }
  }
  return {pool,usable,shared,samePanel}
}
function compareDrift(groups=increments()){
  const {pool}=handovers()
  return groups.map(g=>({...g,rows:g.rows.map(r=>{
    const views=pool[g.clip][r.place][g.dim]
    assert(views.length)
    const upper=Math.max(...views),gap=minimum(r.d)
    return {...r,upper,gap,count:views.length,above:[0,.5,1].map(t=>gap>r.drift&&gap>upper+t)}
  })}))
}
function robustness(groups){
  const all=compareDrift(groups).filter(g=>g.span<=3).flatMap(g=>g.rows)
  return [all.length,...[0,1,2].map(j=>all.filter(v=>v.above[j]).length)]
}
function disjoint(chains){
  // One small region in each of the two videos overlaps a larger named region.
  return chains.map(g=>({...g,rows:g.rows.filter(r=>!(g.key==='hat'&&r.place==='cheek')&&!(g.key==='flower'&&r.place==='bud'))}))
}
function review(){
  const m=increments()
  const validFields=m.filter(t=>t.control!=='色调分离-高光-蓝色')
  const totals={key:summary(m),fields:summary(validFields),all:summary(increments(saved,true))}
  const sequence={}
  for(const length of [2,3]){
    const all=chains(length),strict=chains(length,{strict:true}),fields=chains(length,{fieldOnly:true})
    sequence[length]={all:classify(all),strict:classify(strict),fields:classify(fields),C:classify(all,1),
      half:classify(all,0,.5),two:classify(all,0,2)}
  }
  return {totals,sequence,checks:{key:robustness(m),fields:robustness(validFields),all:robustness(increments(saved,true)),disjoint:[2,3].map(l=>classify(disjoint(chains(l))))}}
}
module.exports={unit,bounds,distance,sign,minimum,increments,summary,result,chains,classify,review,handovers,compareDrift,robustness,disjoint}
if(require.main===module)console.log(JSON.stringify(review(),null,2))
