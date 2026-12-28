'use strict'
// Descriptive source RGB sectors only. The editor identifies the objects.
// The sector edges and colour-span thresholds do not model Meitu's HSL masks.
function hue(r,g,b){
  const hi=Math.max(r,g,b),c=hi-Math.min(r,g,b)
  if(!c)return null
  const h=hi===r?(g-b)/c:hi===g?2+(b-r)/c:4+(r-g)/c
  return (h*60+360)%360
}
const round=x=>Math.round(x*10)/10
// SDR sRGB and Display P3 share the transfer curve. Their primary weights differ.
const lightTable=Float64Array.from({length:256},(_,v)=>{
  const p=v/255
  return p<=.04045?p/12.92:((p+.055)/1.055)**2.4
})
const linearByte=v=>lightTable[v]
const pct=v=>Math.round(v*1e4)/100
const names=['红','橙','黄','黄绿','绿','绿青','青','青蓝','蓝','蓝紫','红紫','玫红']
function sector(degree){return Math.floor((degree+15)/30)%12}
function areaBands(source,after,width,area,weights){
  const [wr,wg,wb]=weights
  const groups=names.map(()=>({n:0,strong:0,y:0,c:0,afterY:0,afterC:0,light:0,next:0}))
  let low=0
  for(let y=area.y1;y<area.y2;y++)for(let x=area.x1;x<area.x2;x++){
    const i=3*(y*width+x)
    const r=source[i],g=source[i+1],b=source[i+2]
    const c=Math.max(r,g,b)-Math.min(r,g,b)
    if(c<8){low++;continue}
    const entry=groups[sector(hue(r,g,b))]
    entry.n++
    if(c>=28)entry.strong++
    entry.y+=wr*r+wg*g+wb*b
    entry.c+=c
    entry.light+=wr*linearByte(r)+wg*linearByte(g)+wb*linearByte(b)
    // Keep the original mask, even if a red subject turns grey or crosses sectors.
    if(after){
      const R=after[i],G=after[i+1],B=after[i+2]
      entry.afterY+=wr*R+wg*G+wb*B
      entry.afterC+=Math.max(R,G,B)-Math.min(R,G,B)
      entry.next+=wr*linearByte(R)+wg*linearByte(G)+wb*linearByte(B)
    }
  }
  const bands=[]
  for(const [k,v] of groups.entries()){
    if(!v.n)continue
    const source=[round(v.y/v.n),round(v.c/v.n)]
    const current=after?[round(v.afterY/v.n),round(v.afterC/v.n)]:null
    const light=pct(v.light/v.n),next=after?pct(v.next/v.n):null
    const opposite=!!after&&(current[0]-source[0])*(next-light)<0
    bands.push({center:k*30,label:names[k],count:v.n,strong:v.strong,
      source,after:current,light,next,opposite})
  }
  return {low,bands:bands.sort((a,b)=>b.count-a.count||a.center-b.center)}
}
function examine(source,after,width,bounds,weights){
  const areas=Object.fromEntries(bounds.map(a=>[a.role,areaBands(source,after,width,a,weights)]))
  const shared=[]
  for(const a of areas.target.bands)for(const b of areas.protect.bands){
    const d=Math.abs(a.center-b.center)
    if(Math.min(d,360-d)>30)continue
    shared.push({target:a.center,protect:b.center,targetCount:a.count,protectCount:b.count})
  }
  return {areas,shared}
}
function notes(result){
  const {areas,shared}=result
  const out=['原片色相分布。RGB 极差 C 小于 8 的点另记，其余按 30° 分组。只定位可能同色的实物，不等同于美图选区。']
  if(result.definition.some(r=>areas[r.role].bands.length))
    out.push('Y′ 是编码读数，相对亮度在线性空间计算，以参考白为百分之百。方向相反时不据此补偿曝光。')
  const values=(q,light)=>'Y′ '+q[0]+'、C '+q[1]+'、相对亮度 '+light+'%'
  for(const {role,label,count} of result.definition){
    const area=areas[role]
    const top=area.bands.slice(0,3).map(b=>b.label+'附近 '+b.center+'° '+b.count+' 点（C≥28 有 '+b.strong+' 点），'+
      values(b.source,b.light)+(b.after?' → '+values(b.after,b.next):'')+(b.opposite?'（明暗方向相反）':''))
    out.push(label+'　C<8 有 '+area.low+'/'+count+' 点。'+(top.length?'按原位置看最多三组　'+top.join('　'):'不强判色相。'))
  }
  const crowded=shared.slice(0,3).map(r=>r.target+'° 与 '+r.protect+'°（'+r.targetCount+' / '+r.protectCount+' 点）')
  out.push(crowded.length?'目标和保护处有同色或邻色，结合面积和实物核对　'+crowded.join('、'):
    '两处没有落在相同或相邻的分组。低彩度、混合光和实际色带范围仍可能牵连。')
  return out
}
module.exports={hue,linearByte,examine,notes}
