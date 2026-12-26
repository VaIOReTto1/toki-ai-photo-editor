// Descriptive comparisons made only after all visual rankings. Display RGB, not RAW.
const {hash,weights,replay}=require('./replay.cjs')
const {match}=require('./check-pixels.cjs')
const assert=require('node:assert/strict')
const round=v=>Math.round(v*1000)/1000
const y=(x,k)=>weights[0]*x[k]+weights[1]*x[k+1]+weights[2]*x[k+2]
function selected(r) {
  return r.final.from==='L'?r.trial.attempt:r.options.find(q=>q.label===r.final.from)
}
function compare(before,after,w,h) {
  assert.equal(before.length,3*w*h)
  assert.equal(after.length,before.length)
  let rgb=0,light=0,mean=0,redBlue=0,edge=0,edges=0
  const hist=new Uint32Array(256)
  for(let k=0;k<before.length;k+=3){
    const d=y(after,k)-y(before,k)
    mean+=d
    light+=Math.abs(d)
    hist[Math.round(y(after,k))]++
    for(let j=0;j<3;j++)rgb+=Math.abs(after[k+j]-before[k+j])
    redBlue+=Math.abs((after[k]-after[k+2])-(before[k]-before[k+2]))
    if(k%(w*3)){
      edge+=Math.abs(y(after,k)-y(after,k-3))
      edges++
    }
    if(k>=w*3){
      edge+=Math.abs(y(after,k)-y(after,k-w*3))
      edges++
    }
  }
  function percentile(p){
    const threshold=Math.ceil(w*h*p)
    let m=0
    for(let i=0;i<256;i++)if((m+=hist[i])>=threshold)return i
    throw new Error('missing pixels')
  }
  const n=w*h
  return {maeY:round(light/n),maeRGB:round(rgb/(3*n)),maeRB:round(redBlue/n),dY:round(mean/n),
     p10:percentile(.1),p90:percentile(.9),neighbor:round(edge/edges)}
}
// Descriptive alignment check, not a semantic identity test.
function luminanceCorrelation(a,b,w,h) {
  const n=16
  const cells=Array.from({length:n*n},()=>[0,0,0])
  for(let j=0,k=0;j<h;j++)for(let i=0;i<w;i++,k+=3){
    const g=cells[Math.floor(n*j/h)*n+Math.floor(n*i/w)]
    g[0]+=y(a,k)
    g[1]+=y(b,k)
    g[2]++
  }
  const [A,B]=[0,1].map(i=>cells.map(c=>c[i]/c[2]))
  const avg=p=>p.reduce((s,x)=>s+x,0)/p.length
  const ma=avg(A),mb=avg(B)
  let t=0,x2=0,y2=0
  for(let k=0;k<A.length;k++){
    const x=A[k]-ma,d=B[k]-mb
    t+=x*d
    x2+=x*x
    y2+=d*d
  }
  return x2*y2===0?null:round(t/Math.sqrt(x2*y2))
}
function analyse(id,original,reference){
  const both=match(id)
  const {width:w,height:h}=both[0]
  assert.equal(reference.length,original.length)
  const frames={O:original}
  for(const r of both){
    assert.equal(r.source,hash(original))
    const v=replay(original,{width:w,height:h},selected(r).recipe).pixels
    assert.equal(r.final.pixels,hash(v))
    frames[r.mode]=v
  }
  const against=Object.fromEntries(Object.entries(frames).map(([k,v])=>[k,compare(reference,v,w,h)]))
  const movement=Object.fromEntries(['B','U'].map(k=>[k,compare(original,frames[k],w,h)]))
  return {id,target:hash(reference),correlation:luminanceCorrelation(original,reference,w,h),
    against,movement,between:compare(frames.B,frames.U,w,h)}
}
module.exports={analyse,luminanceCorrelation,compare,selected}
