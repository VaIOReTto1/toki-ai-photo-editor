'use strict'
// Post-lock only. Reference values must never enter a choice or score.
const assert=require('node:assert/strict')
const fs=require('node:fs'),path=require('node:path')
const {execFileSync}=require('node:child_process')
const {getVersion,loadCache,table,lines,pad,name}=require('./stock.cjs')
const {meter,small,impact}=require('./evidence.cjs')
const {errors,inspect}=require('./alignment.cjs')
const {hash}=require('../blind/replay.cjs')
function unlock(){
 for(const p of ['results.json','confirmation.json','receipt-main.json','receipt-reserve.json'])
   assert(fs.existsSync(path.join(__dirname,p)),'Missing score or replay lock '+p)
 const themes={c:600,d:300,e:300,j:0,k:0,s:0}
 for(const [p,size] of Object.entries(themes)){
   const votes=lines('votes/'+p)
   assert(votes.length>0&&(!size||votes.length===2*size))
   const keys=new Set(votes.map(x=>x.ticket+'/'+x.pass))
   assert.equal(keys.size,votes.length)
   votes.forEach(x=>assert(keys.has(x.ticket+'/'+(3-x.pass))))
 }
 assert.equal(lines('comparisons/j').length,2100)
 assert.equal(lines('decisions/d').length,300)
 assert.equal(lines('decisions/e').length,300)
 assert.equal(lines('comparisons/k').length,1800)
}
function assess(q,a,src,ref,grids){
 const info={id:q.id,source:q.pixels,grid:q.grid}
 if(!ref)return {...info,status:'missing'}
 const [grid,pixels]=grids
 assert.equal(hash(ref.bytes),pixels)
 const pair={...info,pixels,reference:grid,w:ref.raw.width,h:ref.raw.height}
 const align=inspect(src,ref)
 const reason=pixels===q.pixels?'same-pixels':grid===q.grid?'same-grid':align.status
 const out={...pair,status:reason,align}
 if(reason!=='pass')return out
 const boxes=meter(src,a.boxes)
 out.areas=small(boxes.read(ref.bytes))
 out.all=impact(src.bytes,ref.bytes)
 const options=q.wave==='paired'?['O','M','N','P']:['O','M','N']
 out.mae=Object.fromEntries(options.map(k=>[k,errors(k==='O'?src.bytes:getVersion(src,q,a,k).bytes,ref.bytes)]))
 return out
}
function run(root,record){
 unlock()
 const rows=table()
 const cache=JSON.parse(execFileSync('python3',['-I',path.join(__dirname,'reference_grids.py'),root],{
   input:JSON.stringify(rows.map(q=>[q.id,name(q,true)])),encoding:'utf8'}))
 const stats={}
 for(let i=1;i<=50;i++){
   const data=lines('authors/'+pad(i)),list=rows.filter(q=>q.cell===i)
   const old=i>25?lines('control/authors/'+pad(i)):null
   const records=list.map((q,j)=>{
     const a=data[j]
     assert.equal(a.id,q.id)
     const src=loadCache(root,q)
     const ref=cache[q.id]?loadCache(root,q,true):null
     const ev=assess(q,a,src,ref,cache[q.id])
     if(old&&ev.status==='pass'){
       const alt=assess(q,old[j],src,ref,cache[q.id])
       assert.equal(alt.mae.O[0],ev.mae.O[0])
       assert.deepEqual(alt.all,ev.all)
       ev.control={areas:alt.areas,mae:alt.mae}
     }
     stats[ev.status]=(stats[ev.status]||0)+1
     return ev
   })
   const file=path.join(__dirname,'reference',pad(i)+'.jsonl')
   const text=records.map(v=>JSON.stringify(v)+'\n').join('')
   if(record&&!fs.existsSync(file)){
     fs.mkdirSync(path.dirname(file),{recursive:true})
     fs.writeFileSync(file,text,{flag:'wx'})
   }
   assert.equal(hash(Buffer.from(text)),hash(fs.readFileSync(file)),file)
 }
 console.log(stats)
}
module.exports={assess,unlock}
if(require.main===module){
 const [root,flag,...extra]=process.argv.slice(2)
 assert(!extra.length&&root&&(!flag||flag==='--record'))
 run(path.resolve(root),flag==='--record')
}
