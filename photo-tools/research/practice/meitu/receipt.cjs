'use strict'
// Check the optional native replay log against the independently stored text records.
const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict')
const {hash}=require('../blind/replay.cjs')
const original=require('./stock.cjs')
const {pad}=original
const settings={
  main:{start:1,end:25,votes:['c','j','s']},
  reserve:{start:26,end:50,votes:['d','e','k']}
}
const digest=rows=>hash(Buffer.from(rows.join('\n')))
function boardDigest(name,boards){
 const ordered=boards.map(z=>[z.team,z.step,z.sha].join('|'))
 return {name,pages:ordered.length,tiles:boards.reduce((n,z)=>n+z.proof.flat().length,0),ordered:digest(ordered)}
}
function totals(manifests){
 return {sheets:manifests.reduce((n,z)=>n+z.pages,0),tiles:manifests.reduce((n,z)=>n+z.tiles,0)}
}
function expected(phase,catalog=original){
 const {lines}=catalog
 const fresh=phase==='fresh'
 assert(fresh?catalog.experiment==='lightroom':Object.hasOwn(settings,phase)&&catalog===original)
 const {start,end,votes}=fresh?{start:1,end:25,votes:settings.reserve.votes}:settings[phase],checks=[],manifests=[]
 for(const arm of phase==='main'?'a':'ab')for(let cell=start;cell<=end;cell++){
    const prefix=arm==='b'?'control/':''
    const k=pad(cell)
    const a=lines(prefix+'authors/'+k),ev=lines(prefix+'measure/'+k)
    const entries=a.map(({id,options:{O,M,N}},i)=>{
      assert.equal(id,ev[i].id)
      return [id,O.pixels,M.pixels,N.pixels,ev[i].P?.pixels||'-'].join('|')
    })
    checks.push({cell,...(arm==='b'?{arm}:{}),count:entries.length,decoded:digest(entries)})
    manifests.push(boardDigest(arm+k,lines(prefix+'boards/'+arm+k)))
 }
 for(const name of votes)manifests.push(boardDigest(name,lines('boards/'+name)))
 return {checkedSteps:true,checks,...totals(manifests),manifests}
}
function merge(documents){
 const ledger=new Map(),boards=new Map(),withSteps=new Set()
 function dedup(store,key,record){
    if(store.has(key))assert.deepEqual(store.get(key),record)
    store.set(key,record)
 }
 for(const doc of documents){
    assert.deepEqual({sheets:doc.sheets,tiles:doc.tiles},totals(doc.manifests))
    for(const line of doc.checks){
       const key=(line.arm||'a')+pad(line.cell)
       dedup(ledger,key,line)
       if(doc.checkedSteps)withSteps.add(key)
    }
    for(const s of doc.manifests)dedup(boards,s.name,s)
 }
 assert(ledger.size>0&&ledger.size===withSteps.size,'missing step replay')
 const checks=[...ledger.keys()].sort().map(k=>ledger.get(k))
 const manifests=[...boards.values()].sort((a,b)=>a.name<b.name?-1:a.name>b.name?1:0)
 return {checkedSteps:true,checks,...totals(manifests),manifests}
}
function confirm(phase,sources){
 const target=path.join(__dirname,'receipt-'+phase+'.json')
 const required=expected(phase)
 if(sources.length){
    const computed=merge(sources.map(name=>JSON.parse(fs.readFileSync(name,'utf8'))))
    assert.deepEqual(computed,required)
    if(!fs.existsSync(target))fs.writeFileSync(target,JSON.stringify(computed,null,2)+'\n',{flag:'wx'})
 }
 assert.deepEqual(JSON.parse(fs.readFileSync(target,'utf8')),required)
 console.log('Native replay log agrees by case and page',phase,required.checks.reduce((a,b)=>a+b.count,0),totals(required.manifests))
}
module.exports={boardDigest,totals,merge,expected,confirm}
if(require.main===module){
 const [phase,...files]=process.argv.slice(2)
 if(phase){assert(Object.hasOwn(settings,phase));confirm(phase,files)}
 else for(const p of Object.keys(settings))confirm(p,[])
}
