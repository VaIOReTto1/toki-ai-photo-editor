'use strict'
const assert=require('node:assert/strict')
const {unique,authors,finalists,pairs}=require('../audit.cjs')
const db=require('./stock.cjs')
const recipe=wave=>{
 assert.equal(wave,'paired')
 return {'x-QP':'QP','x-SP':'SP'}
}
function run(mode='',start=1,end=25){
 assert(['authors','choices',''].includes(mode))
 assert(Number.isInteger(start)&&Number.isInteger(end)&&start>=1&&end<=25&&start<=end)
 if(mode!=='authors')assert(start===1&&end===25)
 const roster=unique(db.table().filter(r=>r.cell>=start&&r.cell<=end),r=>r.id)
 assert.equal(roster.size,(end-start+1)*12)
 const a=unique(Array.from({length:end-start+1},(_,i)=>authors(start+i,'a',db)).flat(),r=>r.id)
 assert.equal(a.size,roster.size)
 if(mode==='authors')return {authors:a.size}
 const c=finalists(roster,a,'c',db)
 if(mode==='choices')return {selected:c.size}
 return pairs(roster,c,'j',recipe,db)
}
if(require.main===module){
 const [mode,x,y]=process.argv.slice(2)
 console.log('Verified X cases',run(mode,x&&+x,y&&+y))
}
module.exports={recipe,run}
