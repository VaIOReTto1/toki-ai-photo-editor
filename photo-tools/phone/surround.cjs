// Identical centre values in three different surrounds. No phone or photo data.
'use strict'
const assert=require('node:assert/strict')
const {withStudio,stamp}=require('./studio.cjs')
const backgrounds=[24,128,232],levels=[48,128,208],width=768
const trials={
  neutral:{},
  exposure:{'light.exposure':.35},
  brilliance:{'light.brilliance':32},
  shadows:{'light.shadows':32},
  highlights:{'light.highlights':-40},
  stack:{'light.brilliance':32,'light.highlights':-40,'light.shadows':40},
  relaxed:{'light.brilliance':14,'light.highlights':-7,'light.shadows':24}
}
function build(size){
  const rgb=Buffer.alloc(width*width*3)
  for(let y=0;y<width;y++)for(let x=0;x<width;x++){
    const col=x>>8,row=y>>8
    const central=Math.max(Math.abs((x%256)-127.5),Math.abs((y%256)-127.5))<size/2
    const v=central?levels[row]:backgrounds[col],j=3*(y*width+x)
    rgb[j]=rgb[j+1]=rgb[j+2]=v
  }
  return rgb
}
function probe(rgb,size){
  // Always read the same neutral-channel position relative to a patch.
  const result={}
  for(const [role,offset]of Object.entries({centre:0,insideEdge:size/2-2,justOutside:size/2+1,distant:100})){
    result[role]=levels.map((_,i)=>backgrounds.map((_,j)=>rgb[3*((i*256+128)*width+j*256+128+offset)+1]))
  }
  return result
}
async function collect(){
 return withStudio(async({session,env})=>{
   const data=[]
   for(const size of [8,48,144]){
     const raw=build(size),render=await session(raw,width,width)
     const rows={}
     for(const [k,set]of Object.entries(trials)){
       const {rgb}=await render(set)
       if(k==='neutral')assert.ok(rgb.equals(raw))
       rows[k]={output:stamp(rgb),...probe(rgb,size)}
     }
     data.push({size,input:stamp(raw),rows})
   }
   return {env,hardwareReference:false,width,backgrounds,levels,trials,data}
 })
}
module.exports={build,probe,collect}
if(require.main===module)collect().then(q=>console.log(JSON.stringify(q,null,1))).catch(e=>{console.error(e.message);process.exitCode=1})
