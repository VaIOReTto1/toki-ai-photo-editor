'use strict'
// Additional checks chosen AFTER inspecting the results. They do not establish new cutoffs.
const assert=require('node:assert/strict')
const {read}=require('./read.cjs')
const {coordinates}=require('./measure.cjs')
const {hue:sector}=require('../../../../phone/meitu-bands.cjs')
const db=require('./sources.json')

const round=n=>Math.round(n*10)/10
const med=a=>round(a.sort((u,v)=>u-v)[a.length>>1])
function stats(a,b,t,box,step){
  const [sx,sy]=t.shift
  const points=[]
  for(const [x,y] of coordinates(t,box,step)){
    const i=y*a.w+x,j=(y+sy)*b.w+x+sx
    const [r,g,l]=a.data.subarray(3*i,3*i+3)
    const [R,G,L]=b.data.subarray(3*j,3*j+3)
    const span=Math.max(r,g,l)-Math.min(r,g,l)
    const h=sector(r,g,l)
    const err=Math.max(Math.abs(R-r),Math.abs(G-g),Math.abs(L-l))
    points.push({x,y,before:a.y[i],delta:b.y[j]-a.y[i],span,
      deltaSpan:Math.max(R,G,L)-Math.min(R,G,L)-span,red:h===null?null:Math.min(h,360-h),err})
  }
  return points
}
function occupied(points){
  const bounds=[0,16,64,128,192,224,245,256]
  return bounds.slice(1).map((hi,i)=>{
    const q=points.filter(p=>p.before>=bounds[i]&&p.before<hi)
    return [bounds[i],hi,q.length,...(q.length<40?[]:[med(q.map(p=>p.delta))])]
  })
}
function redPresence(points){
  const q=points.filter(p=>p.before>=24&&p.before<232&&p.span>=28)
  const sectors=[15,30,45].map(limit=>q.filter(p=>p.red!==null&&p.red<=limit).length)
  const changed=[0,3,8,16].map(limit=>points.filter(p=>p.err>limit).length)
  return {points:points.length,chromatic:q.length,red:sectors,maxChannelChanges:changed}
}
function phase(points){
  const phases=Array.from({length:4},()=>[])
  for(const {x,y,delta,deltaSpan} of points)phases[2*(y%2)+(x%2)].push([delta,deltaSpan])
  return [0,1].map(i=>{
    const values=phases.map(group=>med(group.map(p=>p[i])))
    return [Math.min(...values),Math.max(...values)]
  })
}
async function inspect(folder){
  const rows=[]
  for(const id of ['cliff','curtain','moon','river','desk','daisies','less','more','red','nullDesk','nullMoon']){
    const t=db.trials.find(row=>row.id===id)
    const [a,b]=await Promise.all(t.files.map(async name=>{
      const f=await read(folder,name)
      assert.equal(f.sha256,db.files[name].sha256)
      return f
    }))
    const points=stats(a,b,t,t.box,4)
    const bands=occupied(points)
    const colours=['red','less','more','nullMoon','nullDesk'].includes(id)?redPresence(points):null
    const patches=Object.fromEntries(Object.entries(t.patches).map(([name,box])=>[name,phase(stats(a,b,t,box,1))]))
    rows.push({id,bands,colours,patches})
  }
  return rows
}
module.exports={sector,occupied,redPresence,phase,inspect}
if(require.main===module){
  const [folder,...rest]=process.argv.slice(2)
  assert(folder&&!rest.length,'Specify a local copy of the tutorial illustrations')
  inspect(folder).then(res=>process.stdout.write('[\n'+res.map(r=>'  '+JSON.stringify(r)).join(',\n')+'\n]\n'))
    .catch(e=>{console.error(e.message);process.exitCode=1})
}
