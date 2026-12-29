'use strict'
// Remeasure published screenshots. This is an alternate summary of observations
// already listed under S, not a new set of trials or independent photographs.
const assert=require('node:assert/strict')
const {read,intersects}=require('../sliders/read.cjs')
const {measure}=require('../sliders/measure.cjs')
const {trials,files}=require('../sliders/sources.json')
const prior=require('../sliders/observed.json')
const limits=[0,55,110,165,220,256]
const round=x=>{
  const v=Math.round(x*100)/100
  return Object.is(v,-0)?0:v // Match the JSON representation of signed zero.
}
function initialBand(x){
  assert(Number.isFinite(x)&&x>=0&&x<=255)
  return limits.findIndex((a,i)=>x>=a&&x<limits[i+1])
}
function stratify(a,b,r,flat=false){
  const [x0,y0,w,h]=r.box,[dx,dy]=r.shift
  const groups=limits.slice(1).map(()=>({n:0,tiles:new Map(),values:[0,0,0,0,0],shifts:[0,0,0,0]}))
  for(let y=y0+2;y<y0+h-1;y+=3)for(let x=x0+2;x<x0+w-1;x+=3){
    if(intersects(x,y,r.omit))continue
    const i=y*a.w+x,j=(y+dy)*b.w+x+dx
    assert(x>=0&&x<a.w&&y>=0&&y<a.h&&x+dx>0&&x+dx<b.w-1&&y+dy>0&&y+dy<b.h-1)
    if(flat){
      let minimum=256,maximum=-1
      for(let u=-1;u<=1;u++)for(let v=-1;v<=1;v++){
        const z=a.y[i+u+v*a.w]
        minimum=Math.min(z,minimum);maximum=Math.max(z,maximum)
      }
      if(maximum-minimum>12)continue
    }
    const ya=a.y[i],yb=b.y[j],g=groups[initialBand(ya)]
    const tile=Math.floor(x/24)+1000*Math.floor(y/24)
    const [R,G,B]=a.data.subarray(3*i,3*i+3),[r1,g1,b1]=b.data.subarray(3*j,3*j+3)
    const dR=r1-R,dB=b1-B
    g.n++;g.tiles.set(tile,(g.tiles.get(tile)||0)+1)
    g.values[0]+=ya
    g.values[1]+=yb-ya
    g.values[2]+=Math.max(r1,g1,b1)-Math.min(r1,g1,b1)-Math.max(R,G,B)+Math.min(R,G,B)
    g.values[3]+=dR-dB
    g.values[4]+=g1-G-.5*(dR+dB)
    for(const [k,off] of [1,-1,b.w,-b.w].entries())g.shifts[k]+=b.y[j+off]-yb
  }
  return groups.map(({n,tiles,values,shifts})=>{
    const coverage=Array.from(tiles.values()).filter(t=>t>=10).length
    const row=n<200||coverage<8?null:[...values.map(x=>round(x/n)),round(Math.max(...shifts.map(Math.abs))/n)]
    return [n,coverage,row]
  })
}
async function compute(dir){
  const data={}
  for(const [index,r] of trials.entries()){
    const [a,b]=await Promise.all(r.files.map(async name=>{
      const x=await read(dir,name)
      assert.equal(x.sha256,files[name].sha256)
      assert.deepEqual([x.w,x.h],files[name].size)
      return x
    }))
    assert.deepEqual(measure(a,b,r),prior[index])
    data[r.id]={all:stratify(a,b,r),flat:stratify(a,b,r,true)}
  }
  return data
}
module.exports={initialBand,stratify,compute}
if(require.main===module){
  const [dir,mode,...more]=process.argv.slice(2)
  assert(dir&&['--check','--print'].includes(mode)&&!more.length)
  compute(dir).then(rows=>{
    if(mode==='--print')process.stdout.write(JSON.stringify(rows)+'\n')
    else assert.deepEqual(rows,require('./comparable.json'))
  }).catch(e=>{console.error(e.message);process.exitCode=1})
}
