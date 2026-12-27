// Optional integration check. Deterministic RGB data only. No photo or file arguments.
'use strict'
const assert=require('node:assert/strict'),sharp=require('sharp')
const {prepare,globalProof,localProof}=require('./process.cjs')
const {blank}=require('./settings.cjs')
const {stamp,withStudio}=require('./studio.cjs')
const height=6240,width=4160
const rectangles={
  target:{rect:[.75,.07,.98,.95],label:'right'},
  reference:{rect:[.38,.1,.60,.80],label:'transition'},
  protect:{rect:[.02,.05,.24,.97],label:'left'}}
const raw={width:height,height:width,channels:3}
async function source(){
  // Stress both axes, clipping, textures, EXIF orientation and a non-power-of-two buffer.
  const rgb=Buffer.alloc(width*height*3)
  for(let x=0;x<raw.width;x++){
    const v=Math.floor(256*x/raw.width)
    for(let y=0,k=x*3;y<raw.height;y++,k+=3*raw.width){
      const a=((x*13+7*y+(x*y)%23)%13)-6
      rgb[k]=Math.max(0,Math.min(255,v+a))
      rgb[k+1]=Math.max(0,Math.min(255,((y>>4)&255)+a))
      rgb[k+2]=Math.max(0,Math.min(255,((x>>6)&1?96:148)+a))
    }
  }
  return sharp(rgb,{raw}).withMetadata({orientation:6}).jpeg({quality:96,chromaSubsampling:'4:4:4'}).toBuffer()
}
async function mask(){
  const map=Buffer.alloc(width*height)
  for(let x=0;x<width;x++){
    const v=Math.max(0,Math.min(255,Math.round((x-width/4)*510/width)))
    for(let i=x;i<map.length;i+=width)map[i]=v
  }
  return sharp(map,{raw:{width,height,channels:1}}).toColourspace('b-w').png().toBuffer()
}
function summary({output,values,tool,toolVersion}){
  return {tool,toolVersion,output,values}
}
async function run(log=()=>{}){
  const input=await source()
  const meta=await sharp(input).metadata()
  assert.deepEqual([meta.width,meta.height,meta.orientation],[height,width,6])
  const frame=await prepare(input,'srgb')
  assert.deepEqual([frame.info.width,frame.info.height],[width,height])
  assert.ok(frame.icc?.length)
  const original={bytes:input.length,dimensions:[height,width],orientation:meta.orientation,sha:stamp(input),
    rgb:stamp(frame.data),icc:stamp(frame.icc)}
  log('synthetic JPEG bytes',original.bytes)
  const recipe={...blank(),name:'合成数值板',reason:'仅测试原大往返',translation:'无手机参照，独立指定非零的编辑器开关'}
  Object.assign(recipe.studio,{曝光:.13,阴影:7,高光:-3,鲜明度:6,自然饱和度:2})
  const global=await globalProof(frame,recipe,async action=>withStudio(async studio=>{
    const over=studio.env.maxTex+1
    await assert.rejects(studio.session(Buffer.alloc(over*3),over,1),/no downscaling/)
    return action(studio)
  }),rectangles)
  assert.ok(global.values.neutralExact)
  log('neutral exact, global RGB changed',global.values.stats.changed)
  const base=await prepare(global.png,'srgb',false)
  assert.ok(base.icc.equals(frame.icc)&&stamp(base.data)===global.output.rgb)
  const local=await localProof(base,await mask(),{curve:[[0,0],[120,115],[255,255]],chroma:.94},
    undefined,rectangles)
  assert.deepEqual(local.values.observations.before.protect,local.values.observations.after.protect)
  assert.ok(local.values.report.protectedPixels>=width*height/4)
  assert.ok(local.values.report.changed>0&&local.values.blendError<=1)
  const final=await prepare(local.png,'srgb',false)
  assert.ok(frame.icc.equals(final.icc)&&stamp(final.data)===local.output.rgb)
  assert.deepEqual(local.output.dimensions,[width,height])
  log('protected',local.values.report.protectedPixels,'exact, dimensions',local.output.dimensions)
  return {type:'synthetic only, no device reference, no release',original,
    global:summary(global),local:summary(local)}
}
if(require.main===module){
  assert.equal(process.argv.length,2)
  run(console.error).then(r=>console.log(JSON.stringify(r,null,2))).catch(e=>{console.error(e);process.exitCode=1})
}
module.exports={run}
