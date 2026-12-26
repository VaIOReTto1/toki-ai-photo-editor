// Recompute research measurements from a licensed, decoded 8-bit RGB array.
// No image is downloaded, saved or published. This does not process customer files.
const assert=require('node:assert/strict')
const {createHash}=require('node:crypto')
const {compile,develop}=require('../../../../sites/film-room/desk/proof.cjs')
const {impact}=require('../../../../sites/film-room/desk/trace.cjs')
const hash=b=>createHash('sha256').update(b).digest('hex')
const weights=[.2126,.7152,.0722]
function makeMask(spec,{width:w,height:h}){
  if(!spec)return undefined
  const [name,...params]=spec.split('.')
  assert(['u','d','l','f','e','z'].includes(name))
  const [ax=50,ay=50,rx=42,ry=43]=params.map(Number)
  assert([ax,ay,rx,ry].every(Number.isFinite)&&rx>0&&ry>0)
  const mask=Buffer.alloc(w*h)
  const gate=v=>v<=0?0:v>=1?1:v*v*(3-2*v)
  for(let j=0;j<h;j++)for(let i=0;i<w;i++){
    const x=(i+.5)*100/w,y=(j+.5)*100/h
    const d=name==='u'?(ax+10-y)/45:name==='d'?(y-ax+10)/45:
      name==='l'?(ax+10-x)/45:name==='f'?(x-ax+10)/45:1.2-Math.hypot((x-ax)/rx,(y-ay)/ry)
    mask[j*w+i]=Math.round(255*(name==='z'?1-gate(d):gate(d)))
  }
  return mask
}
function replay(bytes,raw,recipe) {
  assert(bytes instanceof Uint8Array && Number.isSafeInteger(raw.width) && raw.width>0 &&
    Number.isSafeInteger(raw.height) && raw.height>0 && bytes.length===raw.width*raw.height*3)
  const global=compile(recipe.global)
  const layers=recipe.layers.map(z=>({
    ...compile(z,true),mask:makeMask(z.mask,raw),mix:z.mix??1,range:z.range,hue:z.hue
  }))
  const steps=[]
  let previous=bytes
  for(let i=0;i<=layers.length;i++) {
    const {out,stats}=develop(bytes,global,layers.slice(0,i),weights)
    steps.push({index:i,input:hash(previous),pixels:hash(out),impact:impact(previous,out,raw,weights),
      gamut:stats.gamut,below:stats.below,above:stats.above})
    previous=out
  }
  return {pixels:previous,steps}
}
module.exports={hash,weights,makeMask,replay}
if(require.main===module) {
  const fs=require('node:fs')
  const {width,height,recipe,source,pixels}=JSON.parse(fs.readFileSync(process.argv[2],'utf8'))
  const data=fs.readFileSync(0)
  assert(source===hash(data),'Decoded source RGB differs')
  const result=replay(data,{width,height},recipe)
  assert(pixels===hash(result.pixels),'Final RGB differs')
  console.log(JSON.stringify(result.steps))
}
