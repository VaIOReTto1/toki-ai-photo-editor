// Render an explicit, hand-placed selection. Does not edit any RGB pixel.
// Points refer to upright pixel centres; all radii and feather widths are full-size pixels.
'use strict'
const assert=require('node:assert/strict'),sharp=require('sharp')
const {weight}=require('../../sites/film-room/desk/proof.cjs')
const {windows}=require('../../sites/film-room/desk/relations.cjs')
const keys=(o,allowed)=>{
  assert.ok(o&&typeof o==='object'&&!Array.isArray(o))
  for(const k in o)assert.ok(allowed.includes(k),'Unknown selection field '+k)
}
const inRange=(v,lo,hi)=>Number.isFinite(v)&&v>=lo&&v<=hi
const band=(v,n)=>Array.isArray(v)&&v.length===n&&v.every(Number.isFinite)
function validate(plan,w,h){
  keys(plan,['add','protect','mix','range','hue','requireZero'])
  assert.ok(Array.isArray(plan.add)&&plan.add.length>0&&Array.isArray(plan.protect))
  assert.ok(inRange(plan.mix,0,1)&&plan.mix>0,'Choose a positive mix up to 1')
  if(Object.hasOwn(plan,'requireZero'))assert.equal(typeof plan.requireZero,'boolean')
  if(Object.hasOwn(plan,'range')){
    const r=plan.range
    assert.ok(band(r,4)&&r[0]>=-1&&r[3]<=256&&r[0]<r[1]&&r[1]<=r[2]&&r[2]<r[3],'Check tonal shoulders')
  }
  if(Object.hasOwn(plan,'hue')){
    const r=plan.hue
    assert.ok(band(r,3)&&inRange(r[0],0,360)&&r[1]>=0&&r[2]<=180&&r[2]>r[1],'Check hue limits')
  }
  for(const p of [...plan.add,...plan.protect]){
    keys(p,['path','radius','feather'])
    assert.ok(Array.isArray(p.path)&&p.path.length)
    assert.ok(inRange(p.radius,.5,Math.hypot(w,h))&&inRange(p.feather,0,p.radius),'Check radius and feather')
    for(const a of p.path)assert.ok(band(a,2)&&inRange(a[0],0,w-1)&&inRange(a[1],0,h-1),
      'Use upright pixel coordinates')
  }
}
// Max coverage protects from double darkening at overlapping strokes. A brush
// is a union of round-capped segments, with smoothstep inside each outer edge.
function paint(plane,w,h,strokes){
  for(const {path,radius,feather} of strokes)for(let j=0;j<Math.max(1,path.length-1);j++){
    const [x0,y0]=path[j],[x1,y1]=path[j+1]||path[j]
    const lowX=Math.max(0,Math.ceil(Math.min(x0,x1)-radius)),highX=Math.min(w-1,Math.floor(Math.max(x0,x1)+radius))
    const lowY=Math.max(0,Math.ceil(Math.min(y0,y1)-radius)),highY=Math.min(h-1,Math.floor(Math.max(y0,y1)+radius))
    const dx=x1-x0,dy=y1-y0,d=dx*dx+dy*dy
    for(let y=lowY;y<=highY;y++)for(let x=lowX;x<=highX;x++){
      const i=y*w+x
      if(plane[i]===255)continue
      const t=d?Math.max(0,Math.min(1,((x-x0)*dx+(y-y0)*dy)/d)):0
      const xx=x-x0-t*dx,yy=y-y0-t*dy,dist=xx*xx+yy*yy
      if(dist>=radius*radius)continue
      const f=feather?Math.min(1,(radius-Math.sqrt(dist))/feather):1
      plane[i]=Math.max(plane[i],Math.round(255*f*f*(3-2*f)))
    }
  }
}
function calculate(frame,plan,regions){
  const {info:{width:w,height:h},data,profile}=frame
  assert.ok(['srgb','p3'].includes(profile)&&data.length===w*h*3)
  validate(plan,w,h)
  const add=Buffer.alloc(w*h),protect=Buffer.alloc(w*h)
  paint(add,w,h,plan.add)
  paint(protect,w,h,plan.protect)
  const [wr,wg,wb]=profile==='p3'?[.228975,.691739,.079286]:[.2126,.7152,.0722]
  let active=0
  for(let i=0,j=0;i<add.length;i++,j+=3){
    if(!add[i])continue
    const r=data[j],g=data[j+1],b=data[j+2]
    const opacity=weight(plan,r,g,b,r*wr+g*wg+b*wb,i)
    add[i]=Math.round(add[i]*(1-protect[i]/255)*opacity)
    if(add[i])active++
  }
  assert.ok(active>0&&active<w*h,'No useful local selection')
  const coverage={active,zero:w*h-active,windows:{}}
  if(regions&&Object.keys(regions).length){
    for(const {role,x1,x2,y1,y2,count} of windows(regions,w,h)){
      let selected=0,peak=0,total=0
      for(let y=y1;y<y2;y++)for(let x=x1;x<x2;x++){
        const v=add[y*w+x]
        if(v)selected++
        peak=Math.max(peak,v)
        total+=v
      }
      coverage.windows[role]={count,selected,peak,meanWeight:Math.round(total*1e6/(255*count))/1e6}
    }
  }
  if(plan.requireZero)assert.ok(coverage.windows.protect?.peak===0,
    'Protect window must be defined and have zero coverage. Refine the stroke, do not cut a rectangular hole.')
  return {map:add,coverage}
}
async function render(frame,plan,regions){
  const {map,coverage}=calculate(frame,plan,regions)
  const {info:{width,height}}=frame
  const png=await sharp(map,{raw:{width,height,channels:1}}).toColourspace('b-w').png().toBuffer()
  assert.ok((await sharp(png).extractChannel(0).raw().toBuffer()).equals(map))
  return {png,coverage}
}
module.exports={calculate,render}
