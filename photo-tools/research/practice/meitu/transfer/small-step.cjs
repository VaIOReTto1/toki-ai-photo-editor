'use strict'
// Check the response to one conservative decrement. Use existing picks only. The notes verified by plan() never affect field choice.
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path')
const {hash}=require('../../blind/replay.cjs')
const {getVersion,loadCache}=require('./stock.cjs')
const {meter,small,lightSources}=require('../evidence.cjs')
const {preview}=require('../../../../phone/meitu-preview.cjs')
const {plan}=require('./probe.cjs')
const modes=['mild','base','strong']
function spec(t){
 const fields=lightSources(t.params)
 if(fields.length<2)return null
 const step=Math.min(5,...fields.map(f=>t.params[f]))
 return {id:t.row.id,key:t.key,step,fields}
}
function compute(root,t){
 const rec=spec(t)
 assert(rec)
 const {row,author,key,ev,params}=t
 const src=loadCache(root,row),probe=meter(src,author.boxes)
 assert.deepEqual(ev.source,small(probe.source))
 for(const profile of modes){
    const full=getVersion(src,row,author,key,profile).bytes
    assert.equal(hash(full),ev[key][profile].pixels)
    assert.deepEqual(small(probe.read(full)),ev[key][profile].areas)
    rec[profile]=rec.fields.map(name=>{
       const adjusted={...params,[name]:params[name]-rec.step}
       const response=preview(src.bytes,src.raw,adjusted,profile)
       const out=small(probe.read(response))
       return [hash(response),...out[0].slice(0,2),...out[2].slice(0,2)]
    })
 }
 return rec
}
function run(root,flag){
 const tasks=plan().filter(spec)
 assert.equal(tasks.length,161)
 const body=tasks.map(t=>JSON.stringify(compute(root,t))).join('\n')+'\n'
 const file=path.join(__dirname,'small-step.jsonl')
 if(flag==='--record'&&!fs.existsSync(file))fs.writeFileSync(file,body,{flag:'wx'})
 assert.equal(fs.readFileSync(file,'utf8'),body)
 console.log(tasks.length,'rows',tasks.reduce((s,t)=>s+spec(t).fields.length,0),'field decrements per profile',hash(Buffer.from(body)))
}
module.exports={spec,compute}
if(require.main===module){
 const [root,flag,...rest]=process.argv.slice(2)
 assert(root&&root!=='--record'&&(!flag||flag==='--record')&&!rest.length)
 run(root,flag)
}
