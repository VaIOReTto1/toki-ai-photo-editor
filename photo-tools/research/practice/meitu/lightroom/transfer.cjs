'use strict'
// Descriptive only. These are controlled failed/successful transfer tests, never recipes for a user.
const assert=require('node:assert/strict')
const {errors}=require('../alignment.cjs')
const {hash}=require('../../blind/replay.cjs')
const {impact}=require('../evidence.cjs')
const {format,parse,normalize}=require('../../../../phone/meitu.cjs')
const {base:{correction}}=require('./chart-results.json')
const fields={Exposure:'曝光',Brightness:'亮度',Contrast:'对比度',Saturation:'饱和度'}
const scale={
 D0:{},D1:{Exposure:[46,1]},D2:{Exposure:[46,1],Contrast:[13,20],Saturation:[32,15]}
}
for(const [n,r]of Object.entries({Exposure:'exposure',Contrast:'contrast',Saturation:'saturation'})){
  assert.deepEqual(scale.D2[n],[correction[r].value,correction[r].step])
}
function quantize(t,[num,den]=[1,1]){
 assert.equal(typeof t,'string')
 assert(/^[+-]?\d+(\.\d+)?$/.test(t)&&Number.isFinite(Number(t)))
 const [whole,frac='']=t.replace(/^[+-]/,'').split('.')
 const z=BigInt(whole+frac)*BigInt(num),d=BigInt(den)*10n**BigInt(frac.length)
 const raw=(z*2n+d)/(d*2n)
 const value=(Number(raw>100n?100n:raw))*(t.startsWith('-')?-1:1)||0
 return {value,zero:z!==0n&&value===0,roundedOut:raw>100n,out:z>100n*d}
}
function variants(known){
 for(const k of Object.keys(known))assert(Object.hasOwn(fields,k),'Unexpected field')
 const out={}
 for(const [id,rate]of Object.entries(scale)){
   const settings={},zero=[],limit=[],beyond=[]
   for(const [k,key]of Object.entries(fields)){
     if(!Object.hasOwn(known,k))continue
     const z=quantize(known[k],rate[k])
     settings[key]=z.value
     if(z.zero)zero.push(k)
     if(z.roundedOut)limit.push(k)
     if(z.out)beyond.push(k)
   }
   assert.deepEqual(parse(format(settings)),normalize(settings))
   out[id]={settings,zero,limit,beyond}
 }
 return out
}
const round=x=>Math.round(1000*x)/1000+0
function luma(bytes){
 assert(bytes.length&&bytes.length%3===0)
 const out=new Float64Array(bytes.length/3)
 for(let j=0,k=0;j<bytes.length;j+=3,k++){
    out[k]=.2126*bytes[j]+.7152*bytes[j+1]+.0722*bytes[j+2]
 }
 return out
}
// Fixed rank, conserving exactly a quarter of the mass including a proportional share of ties.
function quarter(values,higher){
 const sorted=values.slice().sort(),n=values.length
 const cut=sorted[higher?n-Math.ceil(n/4):Math.ceil(n/4)-1]
 const sign=higher?1:-1
 let strict=0,ties=0
 for(const v of values)if(sign*(v-cut)>0)strict++;else if(v===cut)ties++
 const part=(n/4-strict)/ties
 assert(part>0&&part<=1)
 return values.map(t=>sign*(t-cut)>0?1:t===cut?part:0)
}
function build(source,reference){
 assert.equal(source.length,reference.length)
 const inp=luma(source),ref=luma(reference),n=ref.length
 const bottom=quarter(inp,false),top=quarter(inp,true)
 return bytes=>{
   assert.equal(bytes.length,source.length)
   const view=luma(bytes)
   let lo=0,hi=0,under=0,over=0,clipDark=0,clipLight=0
   for(let j=0;j<n;j++){
      const d=Math.abs(view[j]-ref[j])
      lo+=bottom[j]*d
      hi+=top[j]*d
      const k=j*3
      const up=Math.max(bytes[k],bytes[k+1],bytes[k+2])
      const down=Math.min(bytes[k],bytes[k+1],bytes[k+2])
      under+=+(down<=5);over+=+(up>=250)
      clipDark+=+(down===0);clipLight+=+(up===255)
   }
   return {pixels:hash(bytes),mae:errors(bytes,reference),tails:[round(4*lo/n),round(4*hi/n)],
       events:[under,over,clipDark,clipLight],delta:impact(source,bytes)}
 }
}
module.exports={fields,scale,quantize,variants,luma,quarter,build}
