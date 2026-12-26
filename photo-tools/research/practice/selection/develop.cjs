// Compile research shorthand and check every cumulative step with the desk engine.
// The decoded, licensed research RGB buffer is supplied by the caller.
const assert=require('node:assert/strict')
const {hash,replay,weights,makeMask}=require('../blind/replay.cjs')
const {compile,develop}=require('../../../../sites/film-room/desk/proof.cjs')
const hmap={r:4,o:28,y:54,g:105,a:178,b:218,p:279,v:333}
function rangeLabel({bytes}){
 const hist = new Uint32Array(256)
 for(let i=0;i<bytes.length;i+=3)hist[Math.round(bytes[i]*.2126+bytes[i+1]*.7152+bytes[i+2]*.0722)]++
 let bins=[],p=0
 for(const q of [.05,.5,.95]) {
   let n=0;for(p=0;p<256;p++)if((n+=hist[p])>=q*bytes.length/3)break
   bins.push(p)
 }
 return bins.join('/')
}
function plan(line,raw){
 const [intent,s,m,h,c,w,...options]=line.trim().split(/\s+/)
 assert(intent.length>=4 && !isNaN(+w),line)
 const tint=!isNaN(+options[0])?+options.shift():0
 const fixed=options[0]?.startsWith('@')
 const points=fixed?options.shift().slice(1).split(',').map(Number):[44,118,203]
 assert(points.length===3&&points[0]>0&&points[0]<points[1]&&points[1]<points[2]&&points[2]<255)
 const nums=[...[s,m,h].map((x,i)=>+x-(fixed?points[i]:0)),+c,+w,tint]
 const opts=(v)=>{
  const [sh,md,hi,ch,wd,tm]=v
   const vals=[fixed?0:Math.max(0,Math.min(sh*.14,12)),points[0]+sh,points[1]+md,points[2]+hi,255+(fixed?0:Math.min(0,hi*.16))]
  for(let i=1;i<5;i++)vals[i]=Math.max(vals[i],vals[i-1]+1)
  for(let i=4;i>=0;i--)vals[i]=Math.min(255+i-4,vals[i])
   return {curve:[0,...points,255].map((k,i)=>[k,Math.round(vals[i]*10)/10]),chroma:1+ch/100,balance:[wd,-tm,-wd]}
 }
 const recipe={global:opts(nums),layers:[]}
 const layers=[]
 for(const z of options) {
   // Explicit intersections, for example e.38.25.25.32&r or d&t.0.8.62.119.
   // Only the last selector decides argument order (hue: chroma first).
   const path=z.split('&'), token=path.pop()
   const [,what,arg]=token.match(/^([a-zA-Z]+(?:[.][0-9.]+)?)([+-]?[\d,.-]+)$/)||[]
  assert(arg,z)
  const p=arg.split(',').map(Number)
  assert(p.every(Number.isFinite),z)
  let spec={},mask
  const amount=p[0]
  let changes=[amount*.6,amount,amount*.55,p[1]||0,p[2]||0,p[3]||0]
  for (const part of [...path,what]){
  const base=part.split('.')[0]
  if(Object.hasOwn(hmap,base)){
   assert(!spec.hue,z)
   spec.hue=[hmap[base],10,base==='o'?28:base==='g'?60:43]
   if (part===what) {
    const d=p[1]||0
    changes=[d*.55,d,d*.65,amount,p[2]||0,p[3]||0]
   }
  }else if(base==='t'){
   assert(!spec.range,z)
   let band=part.split('.').slice(1).map(Number)
   assert(band.length===4&&band.every((v,i)=>v>=0&&v<=255&&(!i||v>=band[i-1])),z)
   if(!band[0])band[0]=-1
   if(band[3]===255)band[3]=256
   assert(band[0]<band[1]&&band[2]<band[3],z)
   spec.range=band
  }else if(['H','M','D'].includes(base)){
   assert(!spec.range,z)
   spec.range=base==='H'?[110,190,255,256]:base==='M'?[20,85,142,215]:[-1,0,52,136]
  }else{
   assert(['u','d','l','f','e','z'].includes(base),z)
   assert(!mask,z)
   assert(!spec.mask,z)
   if(base==='e'||base==='z') {
     const ps=part.split('.').slice(1).map(Number)
     assert(ps.length===4 && ps.every(x=>Number.isFinite(x)&&x>=0&&x<=100) && ps[2]>0 && ps[3]>0,z)
   }
   spec.mask=part
   mask=makeMask(part,raw)
  }
  }
  const opt=opts(changes.map((v,i)=>v+nums[i]))
  recipe.layers.push({...spec,...opt})
  layers.push({...compile(opt),...spec,mask,mix:1})
 }
 return {global:compile(recipe.global),layers,intent,recipe}
}
function record(s,reason,inData,check=true) {
 const {bytes,raw}=inData
 const obj=plan('核对参数 '+s,raw)
 const {pixels,steps}=replay(bytes,raw,obj.recipe)
 if(check)assert(develop(bytes,obj.global,obj.layers,weights).out.equals(pixels))
 return {code:s,reason,recipe:obj.recipe,pixels:hash(pixels),steps}
}
module.exports={plan,record,rangeLabel}
