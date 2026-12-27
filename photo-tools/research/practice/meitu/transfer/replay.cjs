'use strict'
const assert=require('node:assert/strict')
const db=require('./stock.cjs')
const {replay}=require('../replay.cjs')
const [root,a='1',b='25',...phases]=process.argv.slice(2)
assert(root&&Number.isInteger(+a)&&Number.isInteger(+b)&&+a>=1&&+b<=25&&+a<=+b)
if(phases.length)assert(+a===1&&+b===25&&phases.every(x=>x==='c'||x==='j'))
const ids=Array.from({length:+b-+a+1},(_,i)=>+a+i)
replay(root,ids,phases,!phases.length,'a',db).then(r=>console.log(JSON.stringify(r))).catch(e=>{console.error(e);process.exitCode=1})
