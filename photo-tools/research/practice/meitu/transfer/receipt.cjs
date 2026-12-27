'use strict'
// Rebuild the expected manifests from the X records and compare with the actual image replay.
const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict')
const {createHash}=require('node:crypto')
const {lines,pad}=require('./stock.cjs')
const {merge,boardDigest}=require('../receipt.cjs')
function expected(){
 const checks=[],manifests=[]
 for(let cell=1;cell<=25;cell++){
    const t=pad(cell)
    const author=lines('authors/'+t),e=lines('measure/'+t)
    const decoded=author.map((a,j)=>{
       const {id,options:{O,M,N}}=a
       assert.equal(id,e[j].id)
       return [id,O.pixels,M.pixels,N.pixels,e[j].P.pixels].join('|')
    })
    assert.equal(decoded.length,12)
    checks.push({cell,count:12,decoded:createHash('sha256').update(decoded.join('\n')).digest('hex')})
    manifests.push(boardDigest('a'+t,lines('boards/a'+t)))
 }
 for(const k of ['c','j'])manifests.push(boardDigest(k,lines('boards/'+k)))
 return {checkedSteps:true,checks,sheets:manifests.reduce((r,s)=>r+s.pages,0),
    tiles:manifests.reduce((r,s)=>r+s.tiles,0),manifests}
}
function confirm(paths=[]){
 const target=path.join(__dirname,'receipt.json'),read=p=>JSON.parse(fs.readFileSync(p,'utf8'))
 const wanted=expected()
 if(paths.length){
   const playback=merge(paths.map(read))
   assert.deepEqual(playback,wanted)
   if(!fs.existsSync(target))fs.writeFileSync(target,JSON.stringify(playback,null,2)+'\n',{flag:'wx'})
 }
 assert.deepEqual(read(target),wanted)
 return {sheets:wanted.sheets,tiles:wanted.tiles}
}
if(require.main===module)console.log('Complementary playback verified',confirm(process.argv.slice(2)))
module.exports={expected,confirm}
