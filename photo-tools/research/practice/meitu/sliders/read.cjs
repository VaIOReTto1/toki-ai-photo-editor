'use strict'
// Read only. Coordinates refer to the actual downloaded tutorial frames.
// No rescaling or colour matching between paired photographs.
const assert=require('node:assert/strict')
const fs=require('node:fs')
const path=require('node:path')
const {createHash}=require('node:crypto')
const sharp=require('sharp')

async function read(folder,name){
  assert(/^[a-zA-Z0-9-]+\.(?:png|jpg)$/.test(name))
  const buffer=fs.readFileSync(path.join(folder,name))
  const sha256=createHash('sha256').update(buffer).digest('hex')
  const {data,info}=await sharp(buffer,{limitInputPixels:8_000_000})
    .removeAlpha().toColourspace('srgb').raw().toBuffer({resolveWithObject:true})
  assert.equal(info.channels,3)
  const {width:w,height:h}=info
  const y=new Float32Array(w*h)
  for(let i=0;i<y.length;i++){
    y[i]=.2126*data[3*i]+.7152*data[3*i+1]+.0722*data[3*i+2]
  }
  return {w,h,y,data,sha256}
}

// The arrows drawn by tutorial authors need to be excluded in BOTH views.
// Use distances to segments including endpoints, with extra room for JPEG bleed.
function intersects(x,y,omit){
  return omit.some(([ax,ay,bx,by,r])=>{
    const dx=bx-ax,dy=by-ay
    const scale=Math.max(0,Math.min(1,((x-ax)*dx+(y-ay)*dy)/(dx*dx+dy*dy||1)))
    return (x-ax-scale*dx)**2+(y-ay-scale*dy)**2<=r*r
  })
}

function anchors(a,row,step=7){
  const [x0,y0,w,h]=row.box
  assert(x0>=0&&y0>=0&&x0+w<=a.w&&y0+h<=a.h)
  const points=[]
  for(let y=y0+9;y<y0+h-9;y+=step)for(let x=x0+9;x<x0+w-9;x+=step){
    if(intersects(x,y,row.omit))continue
    const i=y*a.w+x
    points.push([x,y,a.y[i+3]-a.y[i-3],a.y[i+3*a.w]-a.y[i-3*a.w]])
  }
  return points
}

// Cosine of signed spatial gradients, hence independent of an additive lift.
// A check on geometry only. Matching structure cannot isolate a slider.
function agreement(points,b,dx,dy){
  let ab=0,aa=0,bb=0,count=0
  for(const [x,y,g,h] of points){
    if(x+dx<3||x+dx>=b.w-3||y+dy<3||y+dy>=b.h-3)continue
    const j=(y+dy)*b.w+x+dx
    const u=b.y[j+3]-b.y[j-3],v=b.y[j+3*b.w]-b.y[j-3*b.w]
    ab+=g*u+h*v
    aa+=g*g+h*h
    bb+=u*u+v*v
    count++
  }
  return count===points.length&&aa*bb>0?ab/Math.sqrt(aa*bb):-1
}

module.exports={read,intersects,anchors,agreement}
