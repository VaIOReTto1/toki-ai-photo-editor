// An explicitly non-native response model for comparing parameter choices offline.
// Inputs are already decoded research RGB patches. No website, photo files or network access.
'use strict'
const assert = require('node:assert/strict')
const {normalize, keys} = require('./meitu.cjs')
const stages = {
  light: ['亮度','对比度','曝光','光感','高光','暗部','氛围'],
  assist: ['智能补光','自然光','弱光','逆光'],
  colour: ['饱和度','色温','色调','褪色'],
  hsl: keys.filter(k=>k.startsWith('HSL-')),
  split: ['色调分离-高光-黄色','色调分离-阴影-蓝色'],
  finish: ['锐化','清晰度','暗角']
}
const profiles = {
  mild: {tone:.7,assist:.45,colour:.75,shadow:.58,high:.48,hsl:.8},
  base: {tone:1,assist:1,colour:1,shadow:.64,high:.42,hsl:1},
  strong: {tone:1.32,assist:1.75,colour:1.24,shadow:.72,high:.36,hsl:1.25}
}
const clamp=(x,a=0,b=1)=>Math.min(b,Math.max(a,x))
const smooth=x=>{x=clamp(x);return x*x*(3-2*x)}
const yOf=(r,g,b)=>.2126*r+.7152*g+.0722*b
const byte=x=>clamp(Math.round(x*255),0,255)
const bin=1024

// Build a nondecreasing curve instead of clipping an additive ramp at either end.
// The scale of each dimension is an explicit hypothesis, not an EV conversion.
function makeTone(q, model) {
  const curve = new Float64Array(bin+1)
  for(let i=0;i<=bin;i++){
    const y=i/bin, low=1-smooth((y-.095)/(model.shadow-.095)),
          high=smooth((y-model.high)/(.935-model.high))
    const tone=.013*q.亮度+.017*q.曝光+.026*q.对比度*(y-.46)
       +.009*q.光感*(1.15-y)+.019*q.暗部*low+.017*q.高光*high
       +.012*q.氛围*(.68-y)
    const assist=.014*q.智能补光*(1-y)+.006*q.自然光*(1.12-y)
       +.016*q.弱光*(1-y)+.016*q.逆光*(low-.25*high)
    const gain=Math.exp(clamp(tone*model.tone+assist*model.assist,-4,4))
    const target=y*gain/(y*gain+(1-y))
    const fade=q.褪色*model.colour/100
    const f=target*(1-.29*fade)+.22*fade
    curve[i]=f
  }
  // Fit monotone knots with a minimum slope. Forward clamping alone can
  // erase a whole range of midtones when several light sliders are stacked.
  const floor=.14/bin, bottom=curve[0], top=curve[bin]-.14
  const levels=[],counts=[]
  for(let i=0;i<=bin;i++){
    let v=clamp(curve[i]-floor*i,bottom,top), n=1
    while(levels.length&&levels.at(-1)>v){
      const k=counts.pop()
      v=(v*n+levels.pop()*k)/(n+k)
      n+=k
    }
    levels.push(v);counts.push(n)
  }
  let start=0
  for(let k=0;k<levels.length;k++){
    for(let j=0;j<counts[k];j++){
      curve[start]=clamp(levels[k]+floor*start)
      start++
    }
  }
  return curve
}
const anchors=[0,30,60,120,180,240,275,318,360]
const names=['红','橙','黄','绿','青','蓝','紫',null,'红']
function bands(q) {
  return names.map(name=>['色相','饱和度','明度'].map(dim=>name?q['HSL-'+dim+'-'+name+'色']:0))
}
function hueOf(r,g,b,hi,chroma){
  if(!chroma)return 0
  const unit=hi===r?(g-b)/chroma:hi===g?2+(b-r)/chroma:4+(r-g)/chroma
  return (unit*60+360)%360
}
// Triangular channels of fully saturated hue. Zero-centre on brightness before recombining.
function primary(deg){
  return clamp(Math.abs(((deg+360)%360)/60-3)-1)
}
function preview(bytes,raw,values,profile='base') {
  const {width:w,height:h,channels}=raw
  assert([w,h].every(v=>Number.isSafeInteger(v)&&v>0)&&channels===3
      && Buffer.isBuffer(bytes)&&bytes.length===w*h*3,'Require decoded 8-bit RGB')
  const q=normalize(values),m=Object.hasOwn(profiles,profile)&&profiles[profile]
  assert(m,'Unknown response profile')
  assert(!q.颗粒&&!q.色散,'Research previews exclude grain and colour fringing')
  if(!Object.values(q).some(Boolean))return Buffer.from(bytes)
  const tone=makeTone(q,m), scales=bands(q), colour=m.colour,
        saturation=1+colour*(.01*q.饱和度+.0038*q.氛围-.0017*q.褪色),
        temp=.00205*q.色温*colour, mag=.0026*q.色调*colour,
        gold=q['色调分离-高光-黄色']*.0024*colour,
        blue=q['色调分离-阴影-蓝色']*.0024*colour
  const out=Buffer.allocUnsafe(bytes.length),withEdges=q.锐化||q.清晰度
  const luma=withEdges?new Float64Array(w*h):null
  for(let i=0,p=0;i<bytes.length;i+=3,p++){
    const r=bytes[i]/255,g=bytes[i+1]/255,b=bytes[i+2]/255
    const y=clamp(yOf(r,g,b)),hi=Math.max(r,g,b),lo=Math.min(r,g,b),c=hi-lo
    const pos=y*bin,j=Math.min(Math.floor(pos),bin-1)
    let v=tone[j]+(tone[j+1]-tone[j])*(pos-j)
    let a=r-y,d=g-y,e=b-y
    if(c>0){
      const hue=hueOf(r,g,b,hi,c)
      let k=0
      while(k<7 && anchors[k+1]<hue)k++
      const f=smooth((hue-anchors[k])/(anchors[k+1]-anchors[k]))
      const first=scales[k],next=scales[k+1]
      const gate=smooth((c-.012)/.15)*m.hsl
      const deltaH=.36*gate*(first[0]*(1-f)+next[0]*f)
      const deltaS=gate*(first[1]*(1-f)+next[1]*f)/100
      const deltaL=.007*gate*(first[2]*(1-f)+next[2]*f)
      v=clamp(v+deltaL*v*(1-v))
      const h2=hue+deltaH
      const R=primary(h2),G=primary(h2-120),B=primary(h2-240)
      const l=yOf(R,G,B),u=c*Math.max(0,1+deltaS)
      a=u*(R-l);d=u*(G-l);e=u*(B-l)
    }
    if(q.暗角){
      const x=((p%w)+.5)/w-.5,z=(Math.floor(p/w)+.5)/h-.5
      v=clamp(v-q.暗角*.006*m.tone*smooth((x*x+z*z-.03)/.47)*v*(1-v))
    }
    // Neutral input stays neutral under HSL. Tint and split toning preserve model luminance.
    const amp=Math.max(0,saturation)*clamp(Math.sqrt((.02+v*(1-v))/(.02+y*(1-y))),.55,1.8)
    const envelope=4*v*(1-v)
    const hot=gold*smooth((v-.4)/.52),cold=blue*smooth((.65-v)/.52)
    const dr=envelope*(temp+.55*hot-.45*cold)
    const dg=envelope*(-mag+.22*hot-.08*cold)
    const db=envelope*(-temp-.65*hot+.70*cold)
    const mid=yOf(dr,dg,db)
    a=a*amp+dr-mid;d=d*amp+dg-mid;e=e*amp+db-mid
    const scale=Math.min(1,(1-v)/Math.max(1e-12,a,d,e),v/Math.max(1e-12,-a,-d,-e))
    out[i]=byte(v+scale*a);out[i+1]=byte(v+scale*d);out[i+2]=byte(v+scale*e)
    if(withEdges)luma[p]=v
  }
  if(withEdges){
    // Estimate small and broader edge contrast independently, bounded near black and white.
    const reach=Math.max(2,Math.round(Math.min(w,h)/48))
    for(let p=0;p<w*h;p++){
      const x=p%w,row=Math.floor(p/w),y=luma[p]
      function gap(rad){
        return y-(luma[p-Math.min(x,rad)]+luma[p+Math.min(w-1-x,rad)]
           +luma[p-w*Math.min(row,rad)]+luma[p+w*Math.min(h-1-row,rad)])/4
      }
      const delta=m.tone*(.010*q.锐化*gap(1)+.007*q.清晰度*gap(reach))
      const v=Math.round(255*clamp(delta,-.45*y,.45*(1-y)))
      for(let i=p*3;i<p*3+3;i++)out[i]=clamp(out[i]+v,0,255)
    }
  }
  return out
}
module.exports={preview,profiles,stages,makeTone}
