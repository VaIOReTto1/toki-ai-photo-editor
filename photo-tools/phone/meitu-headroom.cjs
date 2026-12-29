'use strict'
// Read-only distribution of the displayed image. No exposure recommendation and no edits.
const spaces={
 srgb:{weights:[.2126,.7152,.0722],
   xyz:[[.4124564,.3575761,.1804375],[.2126729,.7151522,.072175],[.0193339,.119192,.9503041]]},
 p3:{weights:[.228975,.691739,.079286],
   xyz:[[.48657095,.26566769,.19821729],[.22897456,.69173852,.07928691],[0,.04511338,1.04394437]]}
}
const samples=Float64Array.from({length:256},(_,v)=>{
 const t=v/255
 return t<=.04045?t/12.92:((t+.055)/1.055)**2.4
})
const fmt2=x=>Math.round(x*100)/100+0
const lab=x=>x>(6/29)**3?Math.cbrt(x):(29/6)**2*x/3+4/29
function valid(ok,s){if(!ok)throw new Error(s)}
function sourceCard(src,roi){return trace(src,roi)}
function trace({data,info,profile},roi,levels){
  const {width:w,height:h,channels:ch}=info
  valid([w,h].every(t=>Number.isSafeInteger(t)&&t>0)&&[3,4].includes(ch),'需要三或四通道图像')
  valid(data&&data.length===w*h*ch&&data.BYTES_PER_ELEMENT===1&&
    (data instanceof Uint8Array || data instanceof Uint8ClampedArray),'需要逐像素 8 位 RGB')
  valid(Object.hasOwn(spaces,profile),'请核实 sRGB 或 Display P3 色域')
  const {weights:[wr,wg,wb],xyz:[xx,yy,zz]}=spaces[profile]
  const [l,t,r,b]=roi??[0,0,w,h]
  valid([l,t,r,b].every(Number.isSafeInteger)&&l>=0&&t>=0&&r<=w&&b<=h&&r>l&&b>t&&
        (roi==null || (Array.isArray(roi)&&roi.length===4)),'超出画面的取样框')
  // Stratify each axis of a large area, preserving all pixels when possible.
  const stride=Math.max(1,Math.sqrt((r-l)*(b-t)/180000))
  const nx=Math.min(180000,Math.max(1,Math.floor((r-l)/stride)))
  const ny=Math.min(Math.floor(180000/nx),Math.max(1,Math.floor((b-t)/stride)))
  const lum=new Float64Array(nx*ny)
  let y245=0,rgb250=0,chroma=0,rr=0,gg=0,bb=0,j=0
  for(let a=0;a<ny;a++){
    const y=t+Math.floor((a+.5)*(b-t)/ny)
    for(let c=0;c<nx;c++){
      const x=l+Math.floor((c+.5)*(r-l)/nx)
      const i=(w*y+x)*ch
      if(ch===4)valid(data[i+3]===255,'透明区域会改变颜色，请换普通不透明照片')
      const R=data[i],G=data[i+1],B=data[i+2]
      const v=wr*R+wg*G+wb*B
      lum[j++]=v
      rr+=R;gg+=G;bb+=B
      y245+=Number(v>=245-1e-10)
      rgb250+=Number(Math.max(R,G,B)>=250)
      const dr=samples[R],dg=samples[G],db=samples[B]
      const Y=lab(yy[0]*dr+yy[1]*dg+yy[2]*db)
      const X=lab((xx[0]*dr+xx[1]*dg+xx[2]*db)/.95047)
      const Z=lab((zz[0]*dr+zz[1]*dg+zz[2]*db)/1.08883)
      chroma+=Math.hypot((X-Y)*500,(Y-Z)*200)>=40?1:0
    }
  }
  valid(j>=4,'取样位置过小')
  if(levels)levels.push(lum.slice())
  lum.sort()
  function q(x){const i=(j-1)*x,a=Math.floor(i);return fmt2(lum[a]+(lum[Math.ceil(i)]-lum[a])*(i-a))}
  function mean(a,b){let s=0;for(let i=a;i<b;i++)s+=lum[i];return fmt2(s/(b-a))}
  const d=Math.floor(j/4),pct=n=>fmt2(n*100/j)
  return {profile,region:[l,t,r,b],count:j,grid:[nx,ny],rgb:[rr,gg,bb].map(k=>fmt2(k/j)),
    D:mean(0,d),M:mean(d,j-d),H:mean(j-d,j),mean:mean(0,j),
    P05:q(.05),P10:q(.1),P50:q(.5),P90:q(.9),P95:q(.95),
    Y245:pct(y245),RGB250:pct(rgb250),C40:pct(chroma)}
}
// Keep groups anchored to the first picture. For identical starting luma, a
// boundary through the group has proportional weight instead of spatial bias.
function pairedCard(before,after,roi){
  valid(before.profile===after.profile&&before.info.width===after.info.width&&
    before.info.height===after.info.height,'请用色域和尺寸相同、同构图的前后图')
  const levels=[]
  const original=trace(before,roi,levels),changed=trace(after,roi,levels)
  const [x,y]=levels,n=x.length,d=Math.floor(n/4)
  const order=Uint32Array.from(x,(_,i)=>i).sort((i,j)=>x[i]-x[j])
  const sums=[0,0,0],edges=[0,d,n-d,n]
  let i=0
  while(i<n){
    let b=i,change=0
    while(b<n&&x[order[b]]===x[order[i]]){
      change+=y[order[b]]-x[order[b]]
      b++
    }
    for(let g=0;g<3;g++){
      const part=Math.max(0,Math.min(b,edges[g+1])-Math.max(i,edges[g]))
      sums[g]+=change*(part/(b-i))
    }
    i=b
  }
  const delta=sums.map((s,i)=>fmt2(s/(edges[i+1]-edges[i])))
  return {original,changed,delta,overall:fmt2(sums.reduce((p,c)=>p+c,0)/n)}
}
function explain(c){
  const t=c.count<(c.region[2]-c.region[0])*(c.region[3]-c.region[1])
    ?'按网格读取约 '+c.count+' 点':'读取 '+c.count+' 点'
  return [
    '原片亮度与颜色　'+c.profile+'　'+t,
    '暗四分之一 '+c.D+'　中间一半 '+c.M+'　亮四分之一 '+c.H,
    '第 5、50、95 百分位　'+[c.P05,c.P50,c.P95].join(' / '),
    '亮度 ≥245　'+c.Y245+'%　任一通道 ≥250　'+c.RGB250+'%　彩度 ≥40　'+c.C40+'%',
    '只描述起点。估算范围不能代替皮肤、衣料或周围环境的实物对照，接近上限也不说明纹理已丢。'
  ].join('\n')
}
module.exports={sourceCard,pairedCard,explain}
if(require.main===module){
 const fs=require('node:fs')
 const {prepare}=require('./process.cjs')
 const [profile,path,flag,...rest]=process.argv.slice(2)
 async function main(){
   if(!path){
     console.log('node meitu-headroom.cjs srgb|p3 原片.jpg [--json]')
     if(profile!=='--help')process.exitCode=1
     return
   }
   valid(Object.hasOwn(spaces,profile)&&!rest.length&&(!flag||flag==='--json'),'请明确 sRGB 或 P3 并只提供一张照片')
   const src=await prepare(fs.readFileSync(path),profile,false)
   valid(profile!=='p3'||src.icc?.length,'P3 图需要经核实的 ICC')
   const card=sourceCard(src)
   console.log(flag?JSON.stringify(card):explain(card))
   if(!src.icc?.length&&!flag)console.log('无 ICC，色域采用调用者指定的 sRGB。')
 }
 main().catch(e=>{console.error('未作取样。'+e.message);process.exitCode=1})
}
