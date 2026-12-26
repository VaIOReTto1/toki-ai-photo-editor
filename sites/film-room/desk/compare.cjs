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
// Optional two-look comparison. The two finalists are declared before seeing
// the sheets. An additional baseline may appear in the first sheet only.
async function compare(folder,names,focus=false) {
  const dir=fs.realpathSync(folder), info=active(dir)
  assert(names.length>=1 && names.length<=3,'Choose 1–3 candidates. Original included automatically.')
  if(focus)assert(names.length>=2,'Choose two finalists before the first look')
  const namesAll=['original',...names]
  assert(new Set(namesAll).size===namesAll.length)
  for(let i=namesAll.length-1;i>0;i--) {
    const j=randomInt(i+1)
    ;[namesAll[i],namesAll[j]]=[namesAll[j],namesAll[i]]
  }
  const tiles=new Map(),key=[]
  let ratio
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
    tiles.set(name,view)
    key.push({name,hash})
  }
  async function compose(order) {
    let x=0,height=0
    const frames=order.map(name=>{
      const {info,data}=tiles.get(name)
      const frame={input:data,left:x,top:0}
      x+=info.width+6
      height=Math.max(height,info.height)
      return frame
    })
    return sharp({create:{width:x-6,height,channels:3,background:'#777'}})
      .composite(frames).png().toBuffer()
  }
  const output=await compose(namesAll)
  // Compare exactly the RGB seen on the sheet, after orientation, ICC conversion,
  // resizing and compositing. Different output files can show the very same tile.
  let offset=0
  for(const item of key){
    const {width,height}=tiles.get(item.name).info
    const rgb=await sharp(output).extract({left:offset,top:0,width,height}).removeAlpha().raw().toBuffer()
    item.view={width,height,rgb:digest(rgb)}
    offset+=width+6
  }
  const p=path.join(dir,'compare-'+randomBytes(6).toString('hex')+'.png')
  const write={mode:0o600,flag:'wx'}
  const record={key,sha:digest(output),display:'rgb-v1'}
  if(focus) {
    assert.equal(new Set(key.map(t=>t.hash)).size,key.length,'Only distinct files can be compared')
    const shapes=new Set(Array.from(tiles.values(),v=>v.info.width+'x'+v.info.height))
    assert.equal(shapes.size,1,'Use equal-size previews for the two looks')
    const order=namesAll.filter(n=>names.slice(0,2).includes(n)).reverse()
    order.splice(randomInt(3),0,'original')
    const other=await compose(order)
    record.focus={order,sha:digest(other)}
    active(dir)
    fs.writeFileSync(p+'.focus.png',other,write)
  }
  active(dir)
  fs.writeFileSync(p,output,write)
  fs.writeFileSync(p+'.json',JSON.stringify(record),write)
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
function reveal(file,choice,note,second=false) {
  assert(note?.trim(),'Record an impression first, including a tie if appropriate')
  const dir=fs.realpathSync(path.dirname(file)),base=path.basename(file)
  assert(/^compare-[0-9a-f]{12}\.png$/.test(base))
  active(dir)
  const manifest=fs.readFileSync(child(dir,base+'.json'))
  const {key,sha,focus}=JSON.parse(manifest)
  assert(!second||focus,'Use confirm only with a two-look comparison')
  assert.equal(digest(fs.readFileSync(child(dir,base))),sha)
  for(const {name,hash} of key) assert.equal(digest(fs.readFileSync(child(dir,name))),hash,'Candidate changed')
  if(focus){
    assert.equal(digest(fs.readFileSync(child(dir,base+'.focus.png'))),focus.sha,'Finalists sheet changed')
    const order=focus.order
    assert(order.length===3&&new Set(order).size===3&&order.includes('original'))
    assert.deepEqual(order.filter(x=>x!=='original'),
      key.map(t=>t.name).filter(x=>x!=='original'&&order.includes(x)).reverse())
  }
  const cards=second?focus.order.map(n=>key.find(t=>t.name===n)):key
  const pick=choice==='tie'||choice==='reject' ? choice : Number(choice)
  assert(typeof pick==='string'||(Number.isInteger(pick)&&pick>=1&&pick<=cards.length),
    '先按从左到右的 1 至 N 选稿，平手填 tie，全部退回填 reject')
  const choiceRecord={pick,firstLook:note,leftToRight:cards.map(t=>t.name),selected:receipt(dir,cards,pick)}
  if(cards.every(t=>t.view)){
    const matches=cards.map((a,i)=>cards.flatMap((b,j)=>j>i &&
      a.view.width===b.view.width && a.view.height===b.view.height &&
      a.view.rgb===b.view.rgb ? [[i+1,j+1]] : [])).flat()
    if(matches.length){
      choiceRecord.equalTiles=matches
      choiceRecord.displayNote='这些位置的展示像素完全一致，不能据此判断两稿有差异。保留第一眼意见，按原尺寸另查。'
    }
  }
  let result=choiceRecord
  if(focus && !second){
    active(dir)
    const first={...choiceRecord,manifest:digest(manifest)}
    fs.writeFileSync(path.join(dir,base+'.first.json'),JSON.stringify(first),{mode:0o600,flag:'wx'})
    // Do not print the choices or identities before the second decision.
    console.log(path.join(dir,base+'.focus.png'))
    return
  }
  if(second){
    const first=JSON.parse(fs.readFileSync(child(dir,base+'.first.json')))
    assert.equal(first.manifest,digest(manifest),'Comparison changed after the first look')
    assert.deepEqual(first.leftToRight,key.map(t=>t.name))
    assert.deepEqual(first.selected,receipt(dir,key,first.pick))
    const distinct=r=>!r.equalTiles?.some(pair=>pair.includes(r.pick))
    const agrees=!!first.selected && first.selected.hash===choiceRecord.selected?.hash &&
      distinct(first)&&distinct(choiceRecord)
    result={...first,second:choiceRecord,agrees}
  }
  active(dir)
  fs.writeFileSync(path.join(dir,base+'.review.json'),JSON.stringify(result),{mode:0o600,flag:'wx'})
  console.log(JSON.stringify(result))
}
const [cmd,...args]=process.argv.slice(2)
if(cmd==='reveal'||cmd==='confirm'){
  assert.equal(args.length,3,'Expected sheet, position and reason')
  reveal(...args,cmd==='confirm')
}else{
  const focus=cmd==='focus'
  compare(focus?args.shift():cmd,args,focus).catch(e=>{console.error(e.message);process.exitCode=1})
}
