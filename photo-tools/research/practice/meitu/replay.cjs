'use strict'
// Optional exact replay from licensed .npy RGB arrays. All previews are in memory.
const assert=require('node:assert/strict')
const {hash}=require('../blind/replay.cjs')
const {render}=require('../selection/display.cjs')
const original=require('./stock.cjs')
const {isolate,observe}=require('./evidence.cjs')

async function replay(root,ids,phases=[],verifySteps=true,arms='a',catalog=original){
 const {table,lines,pad,loadCache,getVersion,baseline}=catalog
 assert(arms==='a'||(['b','ab'].includes(arms)&&ids.every(n=>catalog===original ?
   n>=26&&n<=50 : catalog.experiment==='lightroom'&&n>=1&&n<=25)))
 const tabs=table().filter(r=>ids.includes(r.cell))
 assert(ids.length&&tabs.length===ids.reduce((n,id)=>n+(catalog===original&&id<=25?24:12),0))
 const store=new Map(),sheets=[]
 const put=(id,src)=>{
   const key=id+'/'+hash(src.bytes)
   if(store.has(key)){
      const z=store.get(key)
      assert.deepEqual(z.raw,src.raw)
      assert(z.bytes.equals(src.bytes))
   }else store.set(key,src)
 }
 const checks=[]
 for(const arm of arms)for(const cell of ids){
   const prefix=arm==='b'?'control/':''
   const name=pad(cell)
   const rows=tabs.filter(t=>t.cell===cell)
   const drafts=lines(prefix+'authors/'+name),met=lines(prefix+'measure/'+name),steps=lines(prefix+'steps/'+name)
   const records=[]
   for(const [j,r] of rows.entries()){
     const a=drafts[j],src=loadCache(root,r)
     assert.equal(a.id,r.id)
     put(r.id,src)
     for(const version of ['M','N']){
       put(r.id,getVersion(src,r,a,version))
       if(verifySteps)assert.deepEqual(steps[2*j+Number(version==='N')],isolate(src,a,version))
       if(phases.includes('s')&&r.wave==='new'){
         for(const p of ['mild','strong'])put(r.id,getVersion(src,r,a,version,p))
       }
     }
     if(r.wave==='paired')put(r.id,getVersion(src,r,a,'P'))
     if(verifySteps)assert.deepEqual(met[j],observe(r,src,a))
     records.push([r.id,hash(src.bytes),a.options.M.pixels,a.options.N.pixels,r.wave==='paired'?baseline(r).pixels:'-'].join('|'))
   }
   checks.push({cell,...(arm==='b'?{arm}:{}),count:rows.length,decoded:hash(Buffer.from(records.join('\n')))})
   sheets.push(...lines(prefix+'boards/'+arm+name))
 }
 for(const phase of phases){
   assert(/^[a-z0-9]+$/.test(phase))
   sheets.push(...lines('boards/'+phase))
 }
 let tiles=0
 const summaries=new Map()
 for(const b of sheets){
   const {step,team,ids:batch,...proof}=b
   const grid=proof.proof.map((row,i)=>row.map(tile=>{
     const src=store.get(batch[i]+'/'+tile.pixels)
     assert(src,'Cannot reconstruct '+team+' '+step+' '+batch[i])
     return {...src,title:tile.title}
   }))
   const result=await render(grid)
   assert.deepEqual(result.audit,proof)
   const type=/^[ab]/.test(team)?team:team.slice(0,-2)
   if(!summaries.has(type))summaries.set(type,{name:type,pages:0,tiles:0,ordered:[]})
   const summary=summaries.get(type)
   summary.pages++
   summary.tiles+=grid.flat().length
   summary.ordered.push([team,step,b.sha].join('|'))
   tiles+=grid.flat().length
 }
 return {checkedSteps:verifySteps,checks,sheets:sheets.length,tiles,
    manifests:[...summaries.values()].map(q=>({...q,ordered:hash(Buffer.from(q.ordered.join('\n')))}))}
}
module.exports={replay}
if(require.main===module){
 const [root,start,end,...args]=process.argv.slice(2)
 assert(root&&+start>=1&&+end<=50&&+start<=+end)
 const ids=Array.from({length:+end-start+1},(_,i)=>+start+i)
 const flags=args.filter(s=>s.startsWith('--'))
 assert(flags.every(s=>['--pages-only','--control','--both'].includes(s)))
 assert(!(flags.includes('--control')&&flags.includes('--both')))
 const arms=flags.includes('--both')?'ab':flags.includes('--control')?'b':'a'
 replay(root,ids,args.filter(s=>!s.startsWith('--')),!flags.includes('--pages-only'),arms).then(
   s=>console.log(JSON.stringify(s))).catch(e=>{console.error(e);process.exitCode=1})
}
