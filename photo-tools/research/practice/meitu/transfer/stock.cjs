'use strict'
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path')
const original=require('../stock.cjs')
const {createHash}=require('node:crypto')
const file=k=>fs.readFileSync(path.join(__dirname,k),'utf8')
const lines=k=>file(k+'.jsonl').trimEnd().split('\n').map(r=>JSON.parse(r))
function table(){
 const data=file('inputs.tsv')
 assert.equal(createHash('sha256').update(data).digest('hex'),'a41f757008883711b7763b00c628460b668bc3598a667a1ba7c02a5b7fb8fb05')
 const [header,...rows]=data.trimEnd().split('\n').map(r=>r.split('\t'))
 assert.equal(rows.length,300)
 return rows.map(row=>Object.fromEntries(header.map((k,i)=>[k,k==='cell'?+row[i]:row[i]])))
}
module.exports={...original,file,lines,table}
