// Compare the same pixels at every stage. This is a meter, never a style target.
// Units are native, encoded 8-bit RGB values, not linear light or exposure stops.
const assert = require('node:assert/strict')
const roles = ['target','reference','protect']
const pairs = [['target','reference'],['target','protect'],['reference','protect']]
const round = v => Math.round(1000*v)/1000
const difference = (a,b) => a===null || b===null ? null : round(a-b)
function windows(regions,width,height) {
  assert(Number.isSafeInteger(width) && width>0 && Number.isSafeInteger(height) && height>0)
  return roles.map(role=>{
    const {label,rect} = regions[role]
    const [l,t,r,b] = rect
    assert(Array.isArray(rect) && rect.length===4 && rect.every(Number.isFinite) &&
      0<=l && l<r && r<=1 && 0<=t && t<b && b<=1,'Check region '+role)
    const x1=Math.floor(l*width), x2=Math.ceil(r*width)
    const y1=Math.floor(t*height), y2=Math.ceil(b*height)
    return {role,label,rect,x1,x2,y1,y2,count:(x2-x1)*(y2-y1)}
  })
}
function percentile(hist,count,f) {
  const threshold = Math.ceil(count*f)
  for(let n=0,i=0;i<256;i++)if((n+=hist[i])>=threshold)return i
  throw new Error('Missing pixels')
}
function referenceWindows(frame,regions) {
  const {info:{width,height},weights,data}=frame
  assert(data instanceof Uint8Array && data.length===width*height*3)
  assert(weights.length===3 && weights.every(v=>Number.isFinite(v) && v>=0)
    && Math.abs(weights[0]+weights[1]+weights[2]-1)<.0001)
  const [wr,wg,wb]=weights
  const y=(buf,j)=>buf[j]*wr+buf[j+1]*wg+buf[j+2]*wb
  const areas=windows(regions,width,height)
  for (const a of areas) {
    const hist=new Uint32Array(256)
    for(let v=a.y1;v<a.y2;v++)for(let u=a.x1,j=3*(v*width+u);u<a.x2;u++,j+=3)
      hist[Math.round(y(data,j))]++
    a.cut=[percentile(hist,a.count,.2),percentile(hist,a.count,.8)]
  }
  function measure(buf,a) {
    const {x1,x2,y1,y2,count:n,cut:[lo,hi]}=a
    const hist=new Uint32Array(256)
    const line=new Float64Array(x2-x1)
    let Y=0,warm=0,green=0,span=0,hiY=0,loY=0,hiN=0,loN=0,edge=0,edges=0
    let maxed=0,zero=0
    for(let v=y1;v<y2;v++){
      let prev=0
      for(let u=x1,j=3*(v*width+u);u<x2;u++,j+=3){
        const r=buf[j],g=buf[j+1],b=buf[j+2],l=y(buf,j)
        const high=Math.max(r,g,b),low=Math.min(r,g,b)
        Y+=l;warm+=r-b;green+=g-(r+b)/2;span+=high-low
        hist[Math.round(l)]++
        if(high===255)maxed++
        if(low===0)zero++
        const start=Math.round(y(data,j))
        if(lo<hi && start<=lo){loY+=l;loN++}
        if(lo<hi && start>=hi){hiY+=l;hiN++}
        if(v>y1){edge+=Math.abs(line[u-x1]-l);edges++}
        if(u>x1){edge+=Math.abs(prev-l);edges++}
        line[u-x1]=prev=l
      }
    }
    return {meanY:round(Y/n),p10:percentile(hist,n,.1),p50:percentile(hist,n,.5),
      p90:percentile(hist,n,.9),redMinusBlue:round(warm/n),greenResidual:round(green/n),
      channelSpan:round(span/n),any255:maxed,any0:zero,
      sourceDarkCount:loN,sourceLightCount:hiN,
      dark:loN?round(loY/loN):null,light:hiN?round(hiY/hiN):null,
      sourceBandGap:hiN && loN?round(hiY/hiN-loY/loN):null,
      neighborStep:edges?round(edge/edges):null}
  }
  function read(buf) {
    assert(buf instanceof Uint8Array && buf.length===data.length)
    const result=Object.fromEntries(areas.map(a=>[a.role,measure(buf,a)]))
    result.gaps={}
    for(const [left,right] of pairs) {
      result.gaps[left+'-'+right]=Object.fromEntries(
        ['meanY','redMinusBlue','greenResidual','channelSpan'].map(key=>
          [key,difference(result[left][key],result[right][key])]))
    }
    return result
  }
  const source=read(data)
  const definition=areas.map(({role,label,rect,count,cut})=>({role,label,rect,count,cut}))
  return {definition,source,read}
}

function movement(before,after) {
  const minus=(a,b)=>Object.fromEntries(Object.keys(a).map(k=>[k,difference(b[k],a[k])]))
  const change=Object.fromEntries(roles.map(k=>[k,minus(before[k],after[k])]))
  change.gaps=Object.fromEntries(Object.keys(before.gaps).map(k=>[k,minus(before.gaps[k],after.gaps[k])]))
  return change
}
module.exports={windows,referenceWindows,movement}
