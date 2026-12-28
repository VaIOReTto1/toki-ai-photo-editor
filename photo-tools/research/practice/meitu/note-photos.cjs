'use strict'
// Read-only measurements on three local, published illustration files.
// Boxes are [left,top,right,bottom), relative to a single panel. No photo export.
const assert=require('node:assert/strict')
const fs=require('node:fs')
const sharp=require('sharp')
const {createHash}=require('node:crypto')

const shop={
  anchors:[[15,390,188,592],[429,686,617,812],[192,142,509,340]],
  areas:{
    ceiling:[280,42,560,155], tree:[662,611,876,752], bow:[620,300,880,470],
    cheek:[309,786,340,815], hand:[537,744,567,780],
    coat:[398,1112,496,1210], sleeve:[564,865,626,960], lamp:[475,298,502,325]
  }
}
const dinner={
  anchors:[[10,375,124,628],[412,460,509,579],[141,1084,440,1238]],
  areas:{
    wall:[50,309,132,371], lamp:[423,483,467,552],
    cheek:[241,616,278,643], forehead:[179,558,216,584],
    arm:[65,905,109,970], top:[175,862,317,982], bowl:[181,1111,379,1198]
  }
}
const round=x=>Math.round(x*100)/100+0
async function read(path,width,height) {
  const file=fs.readFileSync(path)
  const {data,info}=await sharp(file).raw().toBuffer({resolveWithObject:true})
  assert.deepEqual([info.width,info.height],[width,height])
  const c=info.channels
  assert(c===3||c===4)
  if(c===4)for(let i=3;i<data.length;i+=4)assert.equal(data[i],255)
  const hash=createHash('sha256').update(file).digest('hex')
  const y=new Float64Array(width*height)
  const rb=new Int16Array(width*height)
  for(let p=0,i=0;p<y.length;p++,i+=c){
    y[p]=.2126*data[i]+.7152*data[i+1]+.0722*data[i+2]
    rb[p]=data[i]-data[i+2]
  }
  return {width,height,y,rb,hash}
}
function measure(image,box,shift){
  const [l,t,r,b]=box
  assert(l+shift>=0&&t>=0&&r>l&&b>t&&r+shift<=image.width&&b<=image.height)
  const values=[]
  let sum=0,rb=0
  for(let y=t;y<b;y++)for(let x=l;x<r;x++){
    const i=y*image.width+x+shift
    sum+=image.y[i]
    rb+=image.rb[i]
    values.push(image.y[i])
  }
  values.sort((a,b)=>a-b)
  const n=values.length
  const p=q=>values[Math.ceil(n*q)-1]
  return {Y:round(sum/n),RB:round(rb/n),p90p10:round(p(.9)-p(.1))}
}
// Verify shared landmarks by a signed finite-difference cosine. The offset
// search only checks layouts. It never moves or aligns an image for measurement.
function anchor(left,right,[l,t,r,b],shift){
  const w=left.width
  assert(w===right.width && l>=5 && t>=5 && r+shift<=w-5 && b<=left.height-5)
  const score=(dx,dy)=>{
    let dot=0,a=0,z=0
    for(let y=t;y<b;y++)for(let x=l;x<r;x++){
      const i=y*w+x,j=i+shift+dx+w*dy
      for(const d of [2,2*w]){
        const v=left.y[i+d]-left.y[i-d],u=right.y[j+d]-right.y[j-d]
        dot+=v*u
        a+=v*v
        z+=u*u
      }
    }
    assert(a*z>0)
    return dot/Math.sqrt(a*z)
  }
  const zero=score(0,0)
  let best=zero,offset=[0,0]
  for(let y=-3;y<=3;y++)for(let x=-3;x<=3;x++){
    const v=score(x,y)
    if(v>best){best=v;offset=[x,y]}
  }
  return {zero:round(zero),best:round(best),offset}
}
function compare(a,b,spec,shift=0){
  const fields=Object.entries(spec.areas)
  return {
    anchors:spec.anchors.map(box=>anchor(a,b,box,shift)),
    areas:Object.fromEntries(fields.map(([key,box])=>[key,[measure(a,box,0),measure(b,box,shift)]])),
    // Simulate a one-pixel horizontal uncertainty in the second reading.
    deltaYRange:Object.fromEntries(fields.map(([key,box])=>{
      const baseline=measure(a,box,0).Y
      const delta=[-1,0,1].map(dx=>round(measure(b,box,shift+dx).Y-baseline))
      return [key,[Math.min(...delta),Math.max(...delta)]]
    }))
  }
}
async function main(args) {
  assert.equal(args.length,3,'Supply two 1080×1440 shop illustrations and the 1080×1350 restaurant comparison')
  const [s1,s2,d]=await Promise.all(args.map((path,i)=>read(path,1080,i===2?1350:1440)))
  return {fileHashes:[s1.hash,s2.hash,d.hash],shop:compare(s1,s2,shop),dinner:compare(d,d,dinner,540)}
}
module.exports={shop,dinner,measure,anchor,compare,main}
if(require.main===module)main(process.argv.slice(2)).then(x=>console.log(JSON.stringify(x,null,2)))
  .catch(e=>{console.error(e.message);process.exitCode=1})
