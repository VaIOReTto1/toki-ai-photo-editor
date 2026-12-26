// Local, first-pass review of existing photographs. Never uploads or modifies inputs.
// node compare.cjs rolls/<group>/<id> candidate.jpg [other.jpg ...]
// node compare.cjs reveal rolls/<group>/<id>/compare-....png 2 'first impression'
const fs = require('node:fs')
const path = require('node:path')
const {randomInt,randomBytes,createHash} = require('node:crypto')
const sharp = require('sharp')
const assert = require('node:assert/strict')
const digest = b => createHash('sha256').update(b).digest('hex')
const child = (dir,name) => {
  assert(name && path.basename(name) === name && !['.','..'].includes(name))
  const p=path.join(dir,name)
  assert(fs.lstatSync(p).isFile())
  return p
}
function active(dir) {
  const root=fs.realpathSync(path.resolve(process.env.TOKI_ROLLS || path.join(__dirname,'..','.local','rolls')))
  assert(path.dirname(path.dirname(dir))===root)
  const info=JSON.parse(fs.readFileSync(child(dir,'info.json')))
  assert(info.expires*1000>Date.now(),'Photo expired')
  return info
}
async function compare(folder,names) {
  const dir=fs.realpathSync(folder), info=active(dir)
  assert(names.length>=1 && names.length<=3,'Choose 1–3 candidates. Original included automatically.')
  const namesAll=['original',...names]
  assert(new Set(namesAll).size===namesAll.length)
  for(let i=namesAll.length-1;i>0;i--) {
    const j=randomInt(i+1)
    ;[namesAll[i],namesAll[j]]=[namesAll[j],namesAll[i]]
  }
  const tiles=[],key=[]
  let x=0,h=0,ratio
  for(const name of namesAll) {
    const data=fs.readFileSync(child(dir,name)), hash=digest(data)
    if(name==='original') assert.equal(hash,info.sha)
    const photo=sharp(data).autoOrient()
    const m=await photo.metadata()
    const r=m.autoOrient.width/m.autoOrient.height
    if(ratio===undefined)ratio=r
    assert(Math.abs(r-ratio)<.001,'Compare matching compositions separately')
    const view=await photo.resize({width:namesAll.length===2?470:365,height:535,fit:'inside',withoutEnlargement:true})
      .toColourspace('srgb').png().toBuffer({resolveWithObject:true})
    tiles.push({input:view.data,left:x,top:0})
    key.push({name,hash})
    x+=view.info.width+6
    h=Math.max(h,view.info.height)
  }
  const output=await sharp({create:{width:x-6,height:h,channels:3,background:'#777'}})
    .composite(tiles).png().toBuffer()
  const p=path.join(dir,'compare-'+randomBytes(6).toString('hex')+'.png')
  active(dir)
  const write={mode:0o600,flag:'wx'}
  fs.writeFileSync(p,output,write)
  fs.writeFileSync(p+'.json',JSON.stringify({key,sha:digest(output)}),write)
  console.log(p)
}
// Reveal the actual winning file only after recording the viewer's choice.
// A layer's incremental pixel count is not a claim about its final benefit.
function receipt(dir,key,pick) {
  if(typeof pick!=='number')return null
  const {name,hash}=key[pick-1]
  if(name==='original')return {name,hash,kind:'original'}
  const log=name+'.proof.json'
  if(!fs.existsSync(path.join(dir,log)))return {name,hash,kind:'external-or-unrecorded'}
  const proof=JSON.parse(fs.readFileSync(child(dir,log),'utf8'))
  assert.equal(proof.output,hash,'Selected proof does not match the chosen photograph')
  const [global,...local]=proof.trace.steps
  return {name,hash,kind:'native',global:global.values,
    layers:local.map(s=>({step:s.n,reason:s.reason,changedAtAdd:s.impact.changed}))}
}
function reveal(file,choice,note) {
  assert(note?.trim(),'Record an impression first, including a tie if appropriate')
  const dir=fs.realpathSync(path.dirname(file)),base=path.basename(file)
  assert(/^compare-[0-9a-f]{12}\.png$/.test(base))
  active(dir)
  const {key,sha}=JSON.parse(fs.readFileSync(child(dir,base+'.json')))
  assert.equal(digest(fs.readFileSync(child(dir,base))),sha)
  for(const {name,hash} of key) assert.equal(digest(fs.readFileSync(child(dir,name))),hash,'Candidate changed')
  const pick=choice==='tie'||choice==='reject' ? choice : Number(choice)
  assert(typeof pick==='string'||(Number.isInteger(pick)&&pick>=1&&pick<=key.length),
    '先按从左到右的 1 至 N 选稿，平手填 tie，全部退回填 reject')
  const result={pick,firstLook:note,leftToRight:key.map(t=>t.name),selected:receipt(dir,key,pick)}
  active(dir)
  fs.writeFileSync(path.join(dir,base+'.review.json'),JSON.stringify(result),{mode:0o600,flag:'wx'})
  console.log(JSON.stringify(result))
}
const [cmd,...args]=process.argv.slice(2)
if(cmd==='reveal')reveal(...args)
else compare(cmd,args).catch(e=>{console.error(e.message);process.exitCode=1})
