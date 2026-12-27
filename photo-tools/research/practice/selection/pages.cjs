// Rebuild full viewing sheets only when the same licensed research arrays are
// supplied. Keep rendered pixels in memory. The default check reads text only.
'use strict'
const fs=require('node:fs'),path=require('node:path')
const assert=require('node:assert/strict')
const {hash}=require('../blind/replay.cjs')
const {open}=require('./reproduce.cjs')
const {render}=require('./display.cjs')
const sources=['authors','c','local','u','f','r']
const input=name=>fs.readFileSync(path.join(__dirname,name))
const records=b=>b.toString('utf8').trim().split('\n').map(s=>JSON.parse(s))
const strip=q=>q.proof.flat().length
function summary(source,manifest){
  const pages=records(manifest)
  const order=p=>{
    const sequence=source==='authors'?'gp':source==='local'?'ls':'v'
    return p.step[0]==='h'?8+Number(p.step.slice(1)):
      (Number(p.step.slice(1))-1)*sequence.length+sequence.indexOf(p.step[0])+1
  }
  pages.sort((a,b)=>a.team===b.team?order(a)-order(b):a.team<b.team?-1:1)
  const orderedPages=hash(Buffer.from(pages.map(p=>[p.team,p.step,p.sha].join('\t')+'\n').join('')))
  return {source,pages:pages.length,lines:pages.reduce((s,q)=>s+q.proof.length,0),
    tiles:pages.reduce((s,q)=>s+strip(q),0),manifest:hash(manifest),orderedPages}
}
async function sheets(pictures,source,manifest){
  for(const board of records(manifest)){
    const {team,step,ids,proof,...rest}=board
    const rows=proof.map((row,line)=>row.map(cell=>{
      const key=ids[line]+'/'+cell.pixels
      const sample=pictures.get(key)
      assert(sample,'Missing pixels for '+team+' '+step+' '+ids[line])
      return {...sample,title:cell.title}
    }))
    const {audit}=await render(rows)
    assert.deepEqual(audit,{...rest,proof},'Page or tile did not match '+team+' '+step)
  }
  return summary(source,manifest)
}
async function replayPages(read,selected=sources){
  const pictures=new Map()
  const check=open(25,selected.some(k=>k==='local'||k==='f'),(id,bytes,raw)=>{
    pictures.set(id+'/'+hash(bytes),{bytes,raw})
  })
  for(let i=1;i<=600;i++){
    const id='G'+String(i).padStart(3,'0')
    const data=read(id)
    assert.ok(Buffer.isBuffer(data))
    await check(id,data)
  }
  const receipts=[]
  for(const name of selected){
    assert(sources.includes(name))
    const r=await sheets(pictures,name,input('boards/'+name+'.jsonl'))
    receipts.push(r)
  }
  return receipts
}
function verifyText(){
  const receipts=JSON.parse(input('page-checks.json'))
  assert.deepEqual(receipts,sources.map(s=>summary(s,input('boards/'+s+'.jsonl'))))
  return receipts
}
async function run(args){
  assert(args.length<=1)
  const receipt=verifyText()
  if(args.length===1){
    const root=fs.realpathSync(args[0])
    const current=await replayPages(id=>{
      const file=path.join(root,id+'.rgb')
      const st=fs.lstatSync(file)
      assert.ok(st.isFile()&&st.size<=147456,'Expected a decoded research array for '+id)
      return fs.readFileSync(file)
    })
    assert.deepEqual(current,receipt)
  }
  console.log(args.length?'Replayed licensed RGB and verified full pages':'Matched saved page hashes to the text manifests',
    receipt.reduce((s,q)=>s+q.pages,0))
}
module.exports={sources,summary,sheets,replayPages,verifyText}
if(require.main===module)run(process.argv.slice(2)).catch(e=>{console.error(e.message);process.exitCode=1})
