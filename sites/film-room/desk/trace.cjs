// Observe native RGB changes between consecutive previews. No JPEG re-encoding or pixel writes.
const assert = require('node:assert/strict')
const {createHash} = require('node:crypto')
const {readFileSync} = require('node:fs')
const sharp = require('sharp')
const sha = data => createHash('sha256').update(data).digest('hex')
const round = n => Math.round(n * 1000) / 1000
const runtime = {
  node: process.version, sharp: sharp.versions.sharp, libvips: sharp.versions.vips,
  engine: sha(readFileSync(require.resolve('./proof.cjs'))),
  recorder: sha(readFileSync(__filename))
}

function impact(a,b,{width,height},weights) {
  assert(a.length===b.length && b.length===3*width*height)
  let left=width,top=height,right=-1,bottom=-1
  let changed=0,lighter=0,darker=0,delta=0,peak=0,atMax=0,atMin=0,whiter=0,blacker=0
  for(let j=0;j<a.length;j+=3) {
    let r=a[j],g=a[j+1],v=a[j+2], dr=b[j]-r,dg=b[j+1]-g,dv=b[j+2]-v
    if(!dr && !dg && !dv)continue
    const dy=dr*weights[0]+dg*weights[1]+dv*weights[2]
    if(dy>.5)lighter++
    if(dy<-.5)darker++
    peak=Math.max(peak,Math.abs(dy))
    changed++
    delta+=dy
    const x=j/3%width, y=Math.floor(j/(3*width))
    left=Math.min(left,x);top=Math.min(top,y)
    right=Math.max(right,x);bottom=Math.max(bottom,y)
    if((dr>0 && b[j]===255)||(dg>0 && b[j+1]===255)||(dv>0 && b[j+2]===255))atMax++
    if((dr<0 && !b[j])||(dg<0 && !b[j+1])||(dv<0 && !b[j+2]))atMin++
    if(Math.min(r,g,v)<245 && Math.min(b[j],b[j+1],b[j+2])>=245)whiter++
    if(Math.max(r,g,v)>10 && Math.max(b[j],b[j+1],b[j+2])<=10)blacker++
  }
  return {
    changed,percent:round(changed*100/(width*height)),
    box:changed?[left,top,right,bottom]:null,
    lighter,darker,avgYOnChanged:round(delta/(changed||1)),peakAbsY:round(peak),
    newMaxPixels:atMax,newMinPixels:atMin,enteredNearWhite:whiter,enteredNearBlack:blacker
  }
}

function notes(recipe) {
  const text = s => typeof s==='string' && s.trim().length>0
  assert(text(recipe.reason),'Write the purpose of the overall treatment in reason')
  const local = recipe.layerNotes
  assert(Array.isArray(local) && local.length===recipe.layers.length && local.every(text),
    'Provide one reason per local layer in layerNotes')
  return [recipe.reason,...local].map(s=>s.trim())
}

function record({data,info,global,layers,recipe,weights,develop,meta,profile,source}) {
  const reasons=notes(recipe)
  const steps=[]
  let previous=data, previousHash=sha(data), final
  const input={file:sha(source),format:meta.format,bytes:source.length,orientation:meta.orientation||1,
    dimensions:[meta.width,meta.height],size:[info.width,info.height],pixels:previousHash,
    profile,icc:meta.icc?sha(meta.icc):null}
  for(let i=0;i<=layers.length;i++) {
    // Every prefix reads the same source. Local layers describe complete alternatives.
    const trial=develop(data,global,layers.slice(0,i),weights)
    const values=i?recipe.layers[i-1]:recipe.global
    const step={n:i+1,task:i?'local':'global',reason:reasons[i],values,
      effective:{curve:values.curve??[[0,0],[255,255]],chroma:values.chroma??1,
        balance:values.balance??[0,0,0],...(i?{mix:values.mix??1}:{})},
      input:previousHash,output:sha(trial.out),
      impact:impact(previous,trial.out,info,weights),renderStats:trial.stats}
    if(i && layers[i-1].mask)step.maskPixels=sha(layers[i-1].mask)
    steps.push(step)
    previous=trial.out
    previousHash=step.output
    if(i===layers.length)final=trial
  }
  return {...final,trace:{version:1,runtime,input,weights,steps,
    output:{format:'png',bitDepth:8,lossless:true,profile,icc:input.icc,size:input.size,pixels:previousHash}}}
}

module.exports={impact,notes,record,runtime}
