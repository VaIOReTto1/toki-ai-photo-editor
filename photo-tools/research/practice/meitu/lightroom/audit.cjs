'use strict'
const assert=require('node:assert/strict')
const {unique,authors,finalists,pairs}=require('../audit.cjs')
const {combine}=require('../control.cjs')
const db=require('./stock.cjs')
function run(mode='',start=1,end=25){
 assert(['authors','choices',''].includes(mode))
 assert(Number.isInteger(start)&&Number.isInteger(end)&&1<=start&&start<=end&&end<=25)
 if(mode!=='authors')assert(start===1&&end===25)
 const roster=unique(db.table().filter(r=>r.cell>=start&&r.cell<=end),r=>r.id)
 assert.equal(roster.size,(end-start+1)*12)
 const finish=(arm,phase)=>{
   const draft=unique(Array.from({length:end-start+1},(_,i)=>authors(start+i,arm,db)).flat(),r=>r.id)
   assert.equal(draft.size,roster.size)
   if(mode==='authors')return draft
   return finalists(roster,draft,phase,db)
 }
 const revised=finish('a','d'),earlier=finish('b','e')
 if(mode==='authors')return {drafts:4*roster.size}
 const both=new Map([...roster.keys()].map(k=>[k,combine(revised.get(k),earlier.get(k),'fresh')]))
 if(mode==='choices')return {selected:both.size}
 return pairs(roster,both,'k',db.comparisons,db)
}
if(require.main===module){
 const [mode,x,y]=process.argv.slice(2)
 console.log('Checked fresh experiment',run(mode,x&&+x,y&&+y))
}
module.exports={run}
