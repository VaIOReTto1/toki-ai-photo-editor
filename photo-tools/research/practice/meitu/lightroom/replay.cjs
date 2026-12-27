'use strict'
const assert=require('node:assert/strict'),path=require('node:path'),fs=require('node:fs')
const stock=require('./stock.cjs')
const {merge,expected}=require('../receipt.cjs')
const {replay}=require('../replay.cjs')
async function rebuild(root,start=1,end=25,mode='all'){
 assert(Number.isInteger(start)&&Number.isInteger(end)&&1<=start&&start<=end&&end<=25)
 assert(['authors','selection','judges','all'].includes(mode))
 const phases={authors:[],selection:['d','e'],judges:['k'],all:['d','e','k']}[mode]
 if(phases.length)assert(start===1&&end===25)
 const ids=Array.from({length:end-start+1},(_,i)=>i+start)
 return replay(root,ids,phases,mode==='authors'||mode==='all','ab',stock)
}
function confirm(files=[]){
 const wanted=expected('fresh',stock)
 const load=p=>JSON.parse(fs.readFileSync(p,'utf8'))
 const file=path.join(__dirname,'receipt.json')
 if(files.length){
   const out=merge(files.map(load))
   assert.deepEqual(out,wanted)
   if(!fs.existsSync(file))fs.writeFileSync(file,JSON.stringify(out,null,2)+'\n',{flag:'wx'})
 }
 assert.deepEqual(load(file),wanted)
 return {records:wanted.checks.length,sheets:wanted.sheets,tiles:wanted.tiles}
}
if(require.main===module){
 const [action,...argv]=process.argv.slice(2)
 if(action==='confirm')console.log('Full independent replay manifest',confirm(argv))
 else{
   const [root,a,b,...extra]=argv
   assert(!extra.length&&root)
   rebuild(root,a&&+a,b&&+b,action).then(o=>console.log(JSON.stringify(o))).catch(e=>{console.error(e);process.exitCode=1})
 }
}
module.exports={rebuild,confirm}
