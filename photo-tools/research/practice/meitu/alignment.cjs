'use strict'
// Pair verification at native cache size. Never rotate, register, crop, or score a candidate here.
const assert=require('node:assert/strict')
const round=x=>Math.round(x*1000)/1000+0
const B=16
function plane({bytes,raw:{width:w,height:h}}){
 assert(w*h*3===bytes.length&&w>=B&&h>=B)
 const y=new Float64Array(w*h),bin=new Float64Array(B*B),count=new Uint32Array(B*B)
 for(let j=0;j<h;j++)for(let i=0;i<w;i++){
   const p=j*w+i,k=p*3,a=B*Math.floor(j*B/h)+Math.floor(i*B/w)
   y[p]=.2126*bytes[k]+.7152*bytes[k+1]+.0722*bytes[k+2]
   bin[a]+=y[p];count[a]++
 }
 for(let p=0;p<bin.length;p++)bin[p]/=count[p]
 const mean=bin.reduce((a,b)=>a+b,0)/bin.length
 const v=bin.map(x=>x-mean)
 const rms=Math.sqrt(v.reduce((s,x)=>s+x*x,0)/bin.length)
 return {y,w,h,v,rms}
}
function symmetry(a,b,k){
 // k bits = transpose, flip x, flip y. Zero is the native orientation.
 let dot=0
 for(let y=0;y<B;y++)for(let x=0;x<B;x++){
   let u=k&1?y:x,v=k&1?x:y
   if(k&2)u=B-1-u
   if(k&4)v=B-1-v
   dot+=a.v[y*B+x]*b.v[v*B+u]
 }
 return dot/Math.max(.0001,a.rms*b.rms*B*B)
}
function edge(a,b,x=0,y=0){
 let xy=0,xx=0,yy=0
 const d=y*a.w+x,w=a.w
 for(let j=3;j<a.h-3;j+=2)for(let i=3;i<w-3;i+=2){
   const p=j*w+i,q=p+d
   const ax=a.y[p+1]-a.y[p-1],ay=a.y[p+w]-a.y[p-w]
   const bx=b.y[q+1]-b.y[q-1],by=b.y[q+w]-b.y[q-w]
   xy+=ax*bx+ay*by;xx+=ax*ax+ay*ay;yy+=bx*bx+by*by
 }
 return xy/Math.max(.0001,Math.sqrt(xx*yy))
}
function inspect(source,ref){
 const a=plane(source),b=plane(ref)
 const ranks=Array.from({length:8},(_,i)=>symmetry(a,b,i))
 const alt=Math.max(...ranks.slice(1)),index=ranks.indexOf(Math.max(...ranks))
 const summary={rms:[round(a.rms),round(b.rms)],corr:round(ranks[0]),alt:round(alt),index}
 if(a.w!==b.w||a.h!==b.h)return {...summary,status:'size'}
 if(Math.min(a.rms,b.rms)<4)return {...summary,status:'weak'}
 if(ranks[0]-alt<.04)return {...summary,status:'orientation'}
 if(ranks[0]<.86)return {...summary,status:'layout'}
 const zero=edge(a,b)
 let best=-2,offset
 for(let y=-2;y<=2;y++)for(let x=-2;x<=2;x++){
    if(x===0&&y===0)continue
    const sim=edge(a,b,x,y)
    if(sim>best){best=sim;offset=[x,y]}
 }
 const status=zero<best-.015?'shift':zero<.58?'edge':'pass'
 return {...summary,zero:round(zero),best:round(best),offset,status}
}
// Mean absolute errors in luma, R-B, G-(R+B)/2 and channel range. All are encoded values.
function errors(a,b){
 assert.equal(a.length,b.length)
 const sums=[0,0,0,0]
 for(let k=0;k<a.length;k+=3){
   const r=a[k]-b[k],g=a[k+1]-b[k+1],v=a[k+2]-b[k+2]
   sums[0]+=Math.abs(.2126*r+.7152*g+.0722*v)
   sums[1]+=Math.abs(r-v)
   sums[2]+=Math.abs(g-(r+v)/2)
   const sat=Math.max(a[k],a[k+1],a[k+2])-Math.min(a[k],a[k+1],a[k+2])
   const ref=Math.max(b[k],b[k+1],b[k+2])-Math.min(b[k],b[k+1],b[k+2])
   sums[3]+=Math.abs(sat-ref)
 }
 return sums.map(s=>round(s*3/a.length))
}
module.exports={inspect,errors}
