'use strict'
// Post-lock visual annotations. Neither this pass nor its loss numbers are blind votes.
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path')
const {table,loadCache,getVersion,lines,pad,file}=require('./stock.cjs')
const {render}=require('../../selection/display.cjs')
const {preview}=require('../../../../phone/meitu-preview.cjs')
const {hash}=require('../../blind/replay.cjs')
const title={C:'Reference C',O:'Original',D0:'D0 same',D1:'D1 exp',D2:'D2 full scale',Q:'Chosen Q'}
const slots=[['O','D0','D1'],['D2','Q','C']]
const digest=/^[a-f0-9]{64}$/
const link=q=>'['+q.id+'](cases/'+pad(q.cell)+'.md#'+q.id.toLowerCase()+')'
function roster(){
 const list=table().filter(q=>q.group==='scene').map(q=>{
  const r=lines('reference/'+pad(q.cell)).find(t=>q.id===t.id)
  assert(r&&r.moves&&r.source===q.pixels)
  if(r.status==='pass'){
    assert.equal(r.truth.pixels,r.reference.pixels)
    assert.equal(r.errors.O.pixels,q.pixels)
  }
  return {q,r}
 })
 assert.equal(list.length,100)
 assert.deepEqual(list.filter(({r})=>r.status!=='pass').map(({q,r})=>[q.id,r.status]),[['L035','orientation']])
 return list.filter(({r})=>r.status==='pass')
}
function expected(q,r,k){
 return {title:q.id+' '+title[k],pixels:k==='C'?r.truth.pixels:r.errors[k].pixels}
}
async function replay(root,target){
 const stack=[]
 for (const {q,r} of target){
   const a=lines('authors/'+pad(q.cell)).find(z=>z.id===q.id)
   const src=loadCache(root,q),ref=loadCache(root,q,true)
   const read=k=>{
     const bytes=k==='C'?ref.bytes:k==='O'?src.bytes:k==='Q'?getVersion(src,q,a,r.selected.Q).bytes:
       preview(src.bytes,src.raw,r.moves.hypotheses[k].settings,'base')
     const t=expected(q,r,k)
     assert.equal(hash(bytes),t.pixels)
     return {bytes,raw:src.raw,title:t.title}
   }
   for(const slot of slots)stack.push(slot.map(read))
 }
 return (await render(stack)).audit
}
function verify(target,audit){
 const {proof,sha,width,height}=audit
 assert(digest.test(sha))
 assert.deepEqual([width,height,proof.length,target.length],[1650,879,6,3])
 for(const [i,{q,r}]of target.entries()){
   for(const [j,keys]of slots.entries()){
     const row=proof[i*2+j]
     assert.equal(row.length,3)
     for(const [k,code]of keys.entries()){
       const t=row[k]
       assert(digest.test(t.tile))
       assert.deepEqual(t,{...expected(q,r,code),tile:t.tile})
     }
   }
 }
}
function paragraph(rows,notes){
 const report=['# 把 99 张多场景照片逐张摆在一起看','',
   '[总表](reference.md) · [明暗方向](direction.md) · [参数的取法](translation-plan.md) · [研究结论](README.md)','',
   '这是锁定盲评与测量后做的复看。原片、同名取整 D0、仅换算曝光 D1、另换对比度和饱和度 D2、自选新稿 Q、专家参考 C，按这个顺序摆成六栏。每页三题。我同时能看到曝光记录和亮度误差，逐行记下肉眼看得出的取舍。这些笔记不增加盲评票，也不覆盖原来的选择。','',
   '99 张有同位置的专家参考。另有 [L035](cases/03.md#l035) 未通过方向检查，跳过这一次六栏比照。画面中的“D2 full scale”只指三个指定字段均按约定比例换算，亮度沿用 D0，白平衡、曲线及其他设置没有转写。D0、D1、D2 和 Q 都是研究近似。','',
   '下面四个误差指每张图相对 C 的平均绝对亮度差，以 8 位编码级表示。误差小只代表亮度更接近这一份参考。细节观察限于每格最长 268 像素的画面，色彩判断不等同于测色。图号可打开完整日志，原图和显示页不随仓库分发。','',
   '| 图号 | 旧曝光 | D0 | D1 | D2 | Q | 六栏复看 |','| --- | --- | --- | --- | --- | --- | --- |']
 for(const {q,r} of rows){
   const t=notes[q.id]
   assert(t.length>=22&&t.length<=188&&t.endsWith('。')&&!/[<>|\r\n;；]/.test(t),q.id)
   const values=['D0','D1','D2','Q'].map(k=>r.errors[k].mae[0].toFixed(2))
   report.push('| '+[link(q),r.moves.known.Exposure,...values,t].join(' | ')+' |')
 }
 return report.join('\n')+'\n'
}
async function check(args){
 assert(args.length<=1)
 const record=args[0]==='--record',root=record?null:args[0]
 const notes=JSON.parse(file('migration.json')),rows=roster(),pages=lines('migration-displays')
 assert.deepEqual(Object.keys(notes),rows.map(({q})=>q.id))
 assert.equal(new Set(Object.values(notes)).size,99)
 assert.equal(pages.length,33)
 assert.equal(new Set(pages.map(z=>z.audit.sha)).size,33)
 for (const [i,{page,audit}]of pages.entries()){
   assert.equal(page,i+1)
   const target=rows.slice(i*3,i*3+3)
   verify(target,audit)
   if(root)assert.deepEqual(await replay(root,target),audit)
 }
 const contents=paragraph(rows,notes)
 if(record)fs.writeFileSync(path.join(__dirname,'migration.md'),contents,{flag:'wx'})
 assert.equal(file('migration.md'),contents)
 console.log('33 displays and 99 six-way descriptions verified.',root?'Replayed source buffers and all tiles.':'No source pixels read.')
}
if(require.main===module)check(process.argv.slice(2)).catch(e=>{console.error(e);process.exitCode=1})
module.exports={verify,roster,paragraph}
