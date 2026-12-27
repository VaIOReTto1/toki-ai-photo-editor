'use strict'
// One-way post-review path. Nothing returns to the authors or decision code.
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path')
const {execFileSync}=require('node:child_process')
const {lines,pad,table,loadCache,name,getVersion}=require('./stock.cjs')
const {preview}=require('../../../../phone/meitu-preview.cjs')
const {hash}=require('../../blind/replay.cjs')
const {assess}=require('../references.cjs')
const {meter:regions,small}=require('../evidence.cjs')
const {build,variants}=require('./transfer.cjs')
function unlock(){
 const {tickets,rows}=require('./audit.cjs').run()
 assert.equal(rows,1800)
 assert.equal(lines('votes/k').length,2*tickets)
 require('./replay.cjs').confirm()
 execFileSync('python3',[path.join(__dirname,'results.py')])
}
function context(uid,root,held,both,q){
 const {reference:grids,settings}=held
 const src=loadCache(root,q)
 const ref=grids?loadCache(root,q,true):null
 const a=both.d.author,b=both.e.author
 assert([a,b,both.d.choice,both.e.choice].every(r=>r.id===q.id&&r.id===uid))
 const frozen=assess(q,a,src,ref,grids)
 const note={id:q.id,source:q.pixels,status:frozen.status,reference:frozen}
 const accesses={q,src,ref,choice:{Q:both.d.choice.Q,B:both.e.choice.Q}}
 if(settings){
   assert(q.group==='scene')
   note.moves={...settings,hypotheses:variants(settings.known)}
 }else assert(q.group!=='scene')
 if(frozen.status!=='pass')return {note,accesses}
 const control=assess(q,b,src,ref,grids)
 assert.equal(control.status,'pass')
 assert.deepEqual(control.all,frozen.all)
 assert.deepEqual(control.mae.O,frozen.mae.O)
 note.control={areas:control.areas,mae:control.mae}
 const roster={O:src.bytes,Q:getVersion(src,q,a,accesses.choice.Q).bytes,
 B:getVersion(src,q,b,accesses.choice.B).bytes}
 if(settings){
   for(const [k,val]of Object.entries(note.moves.hypotheses)){
     roster[k]=preview(src.bytes,src.raw,val.settings,'base')
   }
 }
 const meter=build(src.bytes,ref.bytes)
 note.regions={}
 for(const [arm,owner]of [['new',a],['old',b]]){
    const probe=regions(src,owner.boxes)
    note.regions[arm]=Object.fromEntries(Object.entries(roster).map(([k,v])=>[k,small(probe.read(v))]))
 }
 note.selected=accesses.choice
 note.errors=Object.fromEntries(Object.entries(roster).map(([k,v])=>[k,meter(v)]))
 note.truth=meter(ref.bytes)
 assert.equal(note.truth.pixels,grids[1])
 assert.deepEqual(note.truth.mae,[0,0,0,0])
 assert.deepEqual(note.errors.O.mae,frozen.mae.O)
 assert.deepEqual(note.errors.Q.mae,frozen.mae[accesses.choice.Q])
 assert.deepEqual(note.errors.B.mae,control.mae[accesses.choice.B])
 assert.equal(both.d.choice.key.Q.pixels,note.errors.Q.pixels)
 assert.equal(both.e.choice.key.Q.pixels,note.errors.B.pixels)
 return {note,accesses}
}
function run(root,record){
 unlock()
 const rows=table()
 const meta=JSON.parse(execFileSync('python3',['-I',path.join(__dirname,'held.py'),root],{
   input:JSON.stringify(rows.map(q=>[q.id,name(q,true)])),encoding:'utf8',maxBuffer:4000000}))
 const select=k=>new Map(lines('decisions/'+k).map(z=>[z.id,z]))
 const d=select('d'),e=select('e')
 const stats={},seen=new Set()
 for(let i=1;i<=25;i++){
   const x=lines('authors/'+pad(i)),y=lines('control/authors/'+pad(i))
   const list=rows.filter(q=>q.cell===i).map((q,j)=>{
     const both={d:{author:x[j],choice:d.get(q.id)},e:{author:y[j],choice:e.get(q.id)}}
     const {note}=context(q.id,root,meta[q.id],both,q)
     if(note.status==='pass'){
        const sig=[q.grid,note.reference.reference].join('/')
        assert(!seen.has(sig));seen.add(sig)
     }
     stats[note.status]=(stats[note.status]||0)+1
     return note
   })
   const target=path.join(__dirname,'reference',pad(i)+'.jsonl')
   const output=list.map(r=>JSON.stringify(r)+'\n').join('')
   if(record&&!fs.existsSync(target)){
     fs.mkdirSync(path.dirname(target),{recursive:true})
     fs.writeFileSync(target,output,{flag:'wx'})
   }
   assert.equal(hash(Buffer.from(output)),hash(fs.readFileSync(target)),target)
 }
 return stats
}
module.exports={context,unlock,run}
if(require.main===module){
 const [root,flag,...more]=process.argv.slice(2)
 assert(root&&!more.length&&(!flag||flag==='--record'))
 console.log('Post-lock aligned references',run(path.resolve(root),!!flag))
}
