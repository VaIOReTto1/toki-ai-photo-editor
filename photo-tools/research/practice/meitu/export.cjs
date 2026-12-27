'use strict'
// Output exactly one complete adjustment block. Never aggregate across photos or alternatives.
const {table,lines,pad}=require('./stock.cjs')
const {format,fromCode,parse}=require('../../../phone/meitu.cjs')
const {hash}=require('../blind/replay.cjs')
const assert=require('node:assert/strict')

function bundle(id,mode='Q'){
 const row=table().find(r=>r.id===id)
 assert(row,'查无此研究编号')
 assert(['M','N','S','Q'].includes(mode),'只接受 M、N、S、Q')
 const a=lines('authors/'+pad(row.cell)).find(r=>r.id===id)
 assert(a)
 let sel=mode
 if(mode==='Q'){
   const phase=row.wave==='reserve'?'d':'c'
   sel=lines('decisions/'+phase).find(r=>r.id===id).Q
 }
 if(mode==='S')sel=a.S
 assert(['M','N','O'].includes(sel))
 if(sel==='O')return {id,sel,text:null}
 const code=a.options[sel].code,values=fromCode(code),text=format(values)
 assert.deepEqual(parse(text),values)
 const record=lines('measure/'+pad(row.cell)).find(r=>r.id===id)
 assert.equal(hash(Buffer.from(text)),record[sel].text)
 return {id,sel,text}
}
module.exports={bundle}
if(require.main===module){
 const [id,mode,...rest]=process.argv.slice(2)
 try {
   assert(!rest.length,'一次只处理一张研究图')
   const {text}=bundle(id,mode)
   if(!text){console.error('本次保留原片，不粘贴参数。');process.exitCode=2}
   else process.stdout.write(text)
 }catch(e){console.error('未输出参数。'+e.message);process.exitCode=1}
}
