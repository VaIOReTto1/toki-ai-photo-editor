'use strict'
// Post-hoc diagnostic. Distances cannot pick a picture or substitute for a vote.
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path')
const {table,lines,pad,file,loadCache,getVersion}=require('./stock.cjs')
const {errors}=require('../alignment.cjs')
const {hash}=require('../../blind/replay.cjs')
const values=['QB','QO','BO','qPair','bPair','firsts','alternates']
const plan={QB:'两组终稿',QO:'新稿与原片',BO:'旧稿与原片',qPair:'新组两份备选',bPair:'旧组两份备选',firsts:'两组的第一稿',alternates:'两组的第二稿'}
const tags={portrait:'人像',scene:'多场景',mobile:'手机'}
const unique=(key)=>new Map(lines(key).map(q=>[q.id,q]))
function evidence(){
  assert.equal(JSON.parse(file('receipt.json')).checks.length,50)
  const a=unique('decisions/d'),b=unique('decisions/e')
  const scores=new Map(lines('comparisons/k').filter(q=>q.pair==='QB').map(t=>[t.id,t]))
  return table().map(row=>{
    const id=row.id,q=a.get(id),p=b.get(id),v=scores.get(id)
    assert(q.group===row.group&&p.group===row.group)
    const sig=[row.pixels,...[q,p].flatMap(d=>['M','N','Q'].map(k=>d.key[k].pixels))]
    assert.equal(sig[3]===sig[6],v.result==='same')
    return {id,group:row.group,q:q.Q,b:p.Q,result:v.result,sig}
  })
}
function measure(root,items){
 const inputs=table(),out=[]
 const drafts=k=>new Map(Array.from({length:25},(_,i)=>lines(k+'/'+pad(i+1))).flat().map(z=>[z.id,z]))
 const authors=drafts('authors'),old=drafts('control/authors')
 for(const [n,item]of items.entries()){
   const row=inputs[n],id=row.id
   assert.equal(id,item.id)
   const src=loadCache(root,row),O=src.bytes
   const get=arm=>({O,M:getVersion(src,row,arm.get(id),'M').bytes,N:getVersion(src,row,arm.get(id),'N').bytes})
   const q=get(authors),b=get(old)
   const Q=q[item.q],B=b[item.b]
   assert.deepEqual([O,q.M,q.N,Q,b.M,b.N,B].map(buf=>hash(buf)),item.sig)
   const diag={QB:errors(Q,B),QO:errors(Q,O),BO:errors(B,O),
     qPair:errors(q.M,q.N),bPair:errors(b.M,b.N),firsts:errors(q.M,b.M),alternates:errors(q.N,b.N)}
   out.push({...item,diag})
 }
 return out
}
function check(data,items){
 assert.equal(data.length,300)
 for(const [j,t] of data.entries()){
    const {diag,...item}=t
    assert.deepEqual(item,items[j])
    assert.deepEqual(Object.keys(diag),values)
    for(const [k,v] of Object.entries(diag)){
       assert.equal(v.length,4)
       assert(v.every((n,i)=>Number.isFinite(n)&&n>=0&&n<=([1,2].includes(i)?510:255)))
       if((k==='QB'&&item.result==='same')||(k==='BO'&&item.b==='O')||(k==='QO'&&item.q==='O'))
          assert(v.every(n=>n===0))
    }
    for(const [j,n]of diag.QB.entries()){
       const a=diag.QO[j],b=diag.BO[j]
       assert(n<=a+b+.002&&Math.abs(a-b)<=n+.002)
    }
    if(item.q==='O')assert.deepEqual(diag.QB,diag.BO)
    if(item.b==='O')assert.deepEqual(diag.QB,diag.QO)
    if(item.q===item.b&&item.q!=='O')assert.deepEqual(diag.QB,diag[item.q==='M'?'firsts':'alternates'])
 }
 return data
}
function median(list){
 if(!list.length)return '—'
 const s=list.slice().sort((a,b)=>a-b),n=s.length
 return ((s[n>>1]+s[(n-1)>>1])/2).toFixed(2)
}
function readable(all){
 const md=(labels,args)=>['| '+labels.join(' | ')+' |','| '+labels.map(()=>'---').join(' | ')+' |',...args.map(k=>'| '+k.join(' | ')+' |'),'']
 const table=values.map(k=>[plan[k],all.length,...[0,1,2,3].map(j=>median(all.map(v=>v.diag[k][j])))])
 const changed=all.filter(v=>v.q!=='O'&&v.b!=='O')
 const cases=Object.fromEntries(Object.entries(tags).map(([k,name])=>[name,changed.filter(t=>t.group===k)]))
 cases['全体双改']=changed
 for(const [k,name]of Object.entries({W:'新胜',L:'旧胜',T:'均平',R:'均弃',split:'分歧'}))
    cases[name]=changed.filter(v=>v.result===k)
 assert.equal(Object.values(cases).slice(4).reduce((s,v)=>s+v.length,0),changed.length)
 const summary=Object.entries(cases).map(([k,t])=>{
    const med=(z,j)=>median(t.map(v=>v.diag[z][j]))
    const close=t.filter(v=>v.diag.QB[0]<Math.min(v.diag.QO[0],v.diag.BO[0])).length
    return [k,t.length,med('QO',0),med('BO',0),med('QB',0),med('QB',1),med('QB',2),close]
 })
 return ['# 两份参数不同，画面相差多少？','',
   '[原定验收](counts.md) · [按图交叉](overlap.md) · [计算依据](distance.json)','',
   '看过主比较后，重新解码同一批原片，逐张生成原来提交的四份备选，复核与盲评记录的像素标识。只计算落差，不打开专家答案或增加选票。两稿差得远也可能都不合适。','',
   '以下用原尺寸研究缩图，每个位置比较亮度、红蓝差、绿偏差和最大通道减最小通道。每项先逐像素取绝对差再求整张均值，最后列照片间的中位数。单位为 8 位编码级，单项定义同[参考对照](reference.md)。','',
   ...md(['画面对','张','亮度','红蓝差','绿偏差','通道差'],table),
   '## 只看双方都选了调整稿的照片','',
   '双改指同一原片的两组都没有选回原片。前三行按来源拆分，最后几行按主比较拆分，同一批图不能重复加总。末列要求两版间的亮度距离同时小于各自与原片的亮度距离。每张单独比较，使用千分位记录。','',
   ...md(['范围','张','新与原亮度','旧与原亮度','两版亮度','两版红蓝差','两版绿偏差','两版亮度彼此更近'],summary),
   '距离按整幅平均，少数像素构成的眼神、反光、夕阳或小块招牌可能很重要。接近并不保证保住同一个细节。要解释两人为什么选得不同，仍要回到评语和具体区域。',''].join('\n')
}
function run(root,record){
 const items=evidence()
 const write=(k,body)=>{
   const dst=path.join(__dirname,k)
   if(record&&!fs.existsSync(dst))fs.writeFileSync(dst,body,{flag:'wx'})
   assert.equal(file(k),body)
 }
 if(root)write('distance.json',JSON.stringify(check(measure(root,items),items),null,2)+'\n')
 write('distance.md',readable(check(JSON.parse(file('distance.json')),items)))
}
module.exports={median,evidence,check}
if(require.main===module){
 const [root,action]=process.argv.slice(2)
 assert(!action||action==='--record')
 run(root,action==='--record')
 console.log('Rechecked 7 within-photo comparisons for 300 inputs',root?'from cache':'from saved measurements')
}
