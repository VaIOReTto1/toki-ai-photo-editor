'use strict'
// A counterexample search for editing heuristics. Does not call the app or save previews.
const assert=require('node:assert/strict')
const {preview,profiles}=require('../../../../phone/meitu-preview.cjs')
const {sample,levels}=require('./sensitivity.cjs')
const triads=[
  ['+亮度','+曝光','+光感'],
  ['+智能补光','+亮度','+暗部'],
  ['+自然光','+弱光','+逆光'],
  ['+亮度','-高光','+暗部'],
  ['-对比度','+暗部','+褪色'],
  ['-对比度','+氛围','+饱和度'],
  ['+高光','+色温','+色调分离-高光-黄色'],
  ['-色温','+色调分离-阴影-蓝色','+HSL-饱和度-蓝色'],
  ['+饱和度','+HSL-饱和度-红色','-HSL-饱和度-橙色'],
  ['-HSL-色相-黄色','-HSL-饱和度-黄色','+HSL-明度-黄色']
]
const round=n=>Math.round(n*100)/100+0
const quant=(a,p=.5)=>a.toSorted((x,y)=>x-y)[Math.floor((a.length-1)*p)]
function states(o,raw,names,v,profile){
  assert.equal(names.length,3)
  assert.equal(new Set(names.map(k=>k.slice(1))).size,3)
  return Array.from({length:8},(_,mask)=>{
    if(!mask)return o
    const values={}
    names.forEach((k,i)=>{
      assert(['-','+'].includes(k[0]))
      if(mask&(1<<i))values[k.slice(1)]=k[0]==='+'?v:-v
    })
    return preview(o,raw,values,profile)
  })
}
// Per channel, ABC−AB−AC−BC+A+B+C−O. Report separately from the all-single approximation.
function region(view,lo,len){
  const [o,a,b,ab,c,ac,bc,abc]=view
  let third=0,naive=0,full=0
  const marginal=[0,0,0],solo=[0,0,0]
  for(let j=lo;j<lo+len;j++){
    third+=Math.abs(abc[j]-ab[j]-ac[j]-bc[j]+a[j]+b[j]+c[j]-o[j])
    naive+=Math.abs(abc[j]-a[j]-b[j]-c[j]+2*o[j])
    full+=Math.abs(abc[j]-o[j])
    for(let i=0;i<3;i++){
      marginal[i]+=Math.abs(abc[j]-view[7^(1<<i)][j])
      solo[i]+=Math.abs(view[1<<i][j]-o[j])
    }
  }
  return [third,naive,full,...marginal,...solo].map(u=>u/len)
}
function aggregate(view,n){
  assert(view.every(x=>x.length===n*441))
  const sets=[[],[]]
  const counts=[0,0,0]
  for(let i=0;i<n;i++){
    const a=region(view,i*441,147),p=region(view,i*441+294,147)
    sets[0].push(a);sets[1].push(p)
    // Is a control moving the protected region more than the target when added to the other two?
    for(let j=0;j<3;j++)counts[j]+=+(p[3+j]>a[3+j]+1)
  }
  return [sets.map(rows=>rows[0].map((_,i)=>round(quant(rows.map(r=>r[i]))))),counts,
          sets.map(rows=>[0,1].map(i=>round(quant(rows.map(r=>r[i]),.9))))]
}
function experiment(root){
  const {inputs:o,raw}=sample(root)
  const data={samples:raw.height,levels,profiles:Object.keys(profiles),conditions:[]}
  for(const names of triads){
    const stats=data.profiles.map(p=>levels.map(v=>aggregate(states(o,raw,names,v,p),raw.height)))
    data.conditions.push({names,stats})
  }
  return data
}
module.exports={triads,states,region,aggregate,experiment}
if(require.main===module){
  const [root,mode]=process.argv.slice(2)
  assert(root&&['--check','--print'].includes(mode))
  const result=experiment(root)
  if(mode==='--print')process.stdout.write(JSON.stringify(result)+'\n')
  else {assert.deepEqual(result,require('./triads.json'));console.log('All triple combinations match')}
}
