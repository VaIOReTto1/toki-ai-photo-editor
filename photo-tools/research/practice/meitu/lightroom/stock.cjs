'use strict'
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path')
const original=require('../stock.cjs')
const {createHash}=require('node:crypto')
const file=k=>fs.readFileSync(path.join(__dirname,k),'utf8')
const lines=k=>file(k+'.jsonl').trimEnd().split('\n').map(r=>JSON.parse(r))
function table(){
 const data=file('inputs.tsv')
 assert.equal(createHash('sha256').update(data).digest('hex'),'2da821fb0adbcd7acd923e641db47ecaf5083b779865938d77da8e783ac047a8')
 const [header,...rows]=data.trimEnd().split('\n').map(r=>r.split('\t'))
 assert.equal(rows.length,300)
 const result=rows.map(row=>Object.fromEntries(header.map((k,i)=>[k,k==='cell'?+row[i]:row[i]])))
 const fixed=file('amendments.json')
 assert.equal(createHash('sha256').update(fixed).digest('hex'),'7c956256dc67ae64e4e6e8509c5f9c693c98eac36d57cbea25b8f195307602e6')
 const changes=JSON.parse(fixed)
 assert.equal(changes[0].id,'L189')
 for(const [i,{id,original,replacement}]of changes.entries()){
   const q=result.find(t=>t.id===id)
   assert.equal(q.group,'portrait')
   assert.equal(q.sid,original)
   assert.equal(replacement.reserve,i+1)
   for(const key of ['sid','grid','pixels','similarity'])q[key]=replacement[key]
 }
 assert.equal(new Set(result.map(q=>q.pixels)).size,300)
 return result
}
function comparisons(wave){
 assert.equal(wave,'fresh')
 return {'fresh-QB':'QB','fresh-QO':'QO','fresh-QM':'QM',
         'fresh-QS':'QS','fresh-SU':'SU','fresh-BO':'BO'}
}
module.exports={...original,experiment:'lightroom',file,lines,table,comparisons}
