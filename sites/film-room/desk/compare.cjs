// Local, first-pass review of existing photographs. Never uploads or modifies inputs.
// node compare.cjs rolls/<group>/<id> candidate.jpg [other.jpg ...]
// node compare.cjs reveal rolls/<group>/<id>/compare-....png 2 'first impression'
// For base only, reveal may add 'what the other draft preserves' and
// confirm may add 'what justifies the cost or where to stop'.
const fs = require('node:fs')
const path = require('node:path')
const {randomInt,randomBytes,createHash} = require('node:crypto')
const sharp = require('sharp')
const assert = require('node:assert/strict')
const {isDeepStrictEqual}=require('node:util')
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
// The pre-local comparison is a draft decision. It has no delivery authority.
function globalOnly(dir,info,key) {
  const read=n=>fs.readFileSync(child(dir,n))
  const vision=digest(read('vision.json'))
  const direction=fs.existsSync(path.join(dir,'directions.json'))?digest(read('directions.json')):null
  const manual=[]
  for(const {name,hash} of key){
    if(name==='original')continue
    const native=name+'.proof.json'
    if(!fs.existsSync(path.join(dir,native))){
      assert(fs.existsSync(path.join(dir,name+'.steps.json')),'External drafts require their own journal')
      const journal=JSON.parse(read(name+'.steps.json'))
      assert(journal.source===info.sha && journal.result===hash,'Check the external draft journal')
      assert(journal.phase!=='local' && !(journal.steps||[]).some(s=>s.action==='local'&&s.decision!=='revert'),
        'A local edit cannot be used as a global baseline')
      if(journal.workflow==='phone-v1'){
        assert.equal(journal.phase,'global','A local edit cannot be used as a global baseline')
        const locked=journal.locked
        assert(locked?.source===info.sha && locked.vision===vision && locked.direction===direction,
          'Check the global manual draft against the current intention')
        assert(!journal.steps.some(s=>s.action==='local'),'Include only the global proof')
        assert(journal.recipe===digest(read(name.replace(/\.png$/,'.phone.json'))),'Check the original phone recipe')
      }
      const modified=n=>fs.statSync(child(dir,n),{bigint:true}).mtimeNs
      assert(modified(name)>=modified(direction?'directions.json':'vision.json'),
        'Export external drafts after the current direction is locked')
      manual.push(name)
      continue
    }
    const p=JSON.parse(read(native))
    assert(p.source===info.sha && p.output===hash && p.vision===vision && p.direction===direction,
      'Check the draft, source and current direction')
    assert(!p.control && !p.recipe.layers.length && Object.keys(p.recipe.global).length,
      'Use two global drafts before local adjustments')
  }
  return manual
}
// Both finalists must be able to win the same review. A shared base may
// itself be the second finalist. A local-only edit uses the source.
function checkFinalists(dir,names,key) {
  const recipes=new Map()
  const phone=new Map()
  for(const {name,hash}of key){
    if(name==='original'||!fs.existsSync(path.join(dir,name+'.steps.json')))continue
    const log=JSON.parse(fs.readFileSync(child(dir,name+'.steps.json')))
    if(log.workflow!=='phone-v1')continue
    assert.equal(log.result,hash,'Re-export a changed external proof')
    assert(log.phase==='global'||log.phase==='local')
    phone.set(name,log)
  }
  for(const [i,name]of names.slice(0,2).entries()){
    const log=phone.get(name)
    if(!log)continue
    if(log.phase==='global'){
      assert(names.length!==4,'Only local finalists are paired with two baselines')
      continue
    }
    const b=log.steps.at(-2)?.parameters?.basis
    assert(b && b.base!==name && key.some(x=>x.name===b.base&&x.hash===b.baseHash),
      'Include the matching global baseline of each local finalist')
    if(b.base!=='original'){
      assert(phone.get(b.base)?.phase==='global','Expected a matching global Photo Studio draft')
      assert.equal(digest(fs.readFileSync(child(dir,b.base+'.steps.json'))),b.journal,'Baseline journal changed')
    }
    if(names.length===4)assert.equal(names[i+2],b.base,'Check the order of the two global baselines')
  }
  for(const {name,hash} of key){
    if(name==='original'||!fs.existsSync(path.join(dir,name+'.proof.json')))continue
    const p=JSON.parse(fs.readFileSync(child(dir,name+'.proof.json')))
    assert(p.output===hash&&!p.control,'Check candidate and proof')
    recipes.set(name,p.recipe)
  }
  for(const name of names.slice(0,2)){
    const draft=recipes.get(name)
    if(!draft?.layers.length||!Object.keys(draft.global).length)continue
    assert([...recipes.values()].some(r=>!r.layers.length&&isDeepStrictEqual(r.global,draft.global)),
      'Include the matching global baseline of each local finalist')
  }
  if(names.length!==4)return null
  const pairs=[[names[0],names[2]],[names[1],names[3]]]
  for(const [name,base]of pairs){
    const local=recipes.get(name),global=recipes.get(base)
    if(!local)continue
    assert(local.layers.length && Object.keys(local.global).length && global && !global.layers.length,
      'Use two local finalists and their respective global baselines')
    assert.deepEqual(local.global,global.global,'Check the order of the two global baselines')
  }
  return Object.fromEntries(pairs)
}
// Optional two-look comparison. The two finalists are declared before seeing
// the sheets. One shared baseline or two respective baselines appear only in the first look.
function checkCycle(key,focus,purpose) {
  const last=focus.cycle
  assert(last && purpose==='prelocal' && focus.rotation==='cyclic-v2' && focus.allMoved,
    'Only a three-position prelocal decision has a third view')
  const ids=key.map(q=>q.name)
  assert.equal(ids.length,3)
  assert.deepEqual(last.order.slice().sort(),ids.slice().sort(),'Third view candidates changed')
  for(let i=0;i<3;i++)assert.equal(new Set([ids[i],focus.order[i],last.order[i]]).size,3,
    'Each candidate must appear in all three positions')
}

async function compare(folder,names,focus=false,baseOnly=false,draw=randomInt,cycle=false) {
  const dir=fs.realpathSync(folder), info=active(dir)
  if(baseOnly)assert(focus && names.length===2,'Choose exactly two global drafts')
  if(focus)assert(names.length>=2 && names.length<=4,'Choose two finalists followed by up to two baselines')
  else assert(names.length>=1 && names.length<=3,'Choose 1–3 candidates. Original included automatically.')
  const namesAll=['original',...names]
  assert(new Set(namesAll).size===namesAll.length)
  for(let i=namesAll.length-1;i>0;i--) {
    const j=draw(i+1)
    ;[namesAll[i],namesAll[j]]=[namesAll[j],namesAll[i]]
  }
  const tiles=new Map(),key=[]
  let ratio
  for(const name of namesAll) {
    const data=fs.readFileSync(child(dir,name)), hash=digest(data)
    if(name==='original') assert.equal(hash,info.sha)
    // Decode first. Otherwise JPEG shrink-on-load and full PNG resampling can
    // give different textures to the very same displayed RGB source.
    const upright=await sharp(data,{failOn:'warning'}).autoOrient().toColourspace('srgb')
      .raw().toBuffer({resolveWithObject:true})
    const {width,height,channels}=upright.info
    const photo=sharp(upright.data,{raw:{width,height,channels}})
    const r=width/height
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
  const record={key,sha:digest(output),display:'rgb-v1',sampling:'upright-full-srgb-then-fit'}
  if(baseOnly){
    record.purpose='prelocal'
    record.manual=globalOnly(dir,info,key)
  }
  if(focus) {
    assert.equal(new Set(key.map(t=>t.hash)).size,key.length,'Only distinct files can be compared')
    const shapes=new Set(Array.from(tiles.values(),v=>v.info.width+'x'+v.info.height))
    assert.equal(shapes.size,1,'Use equal-size previews for the two looks')
    let order
    if(baseOnly){
      // Two possible derangements. Randomize without looking at the original's position.
      const by=2-draw(2)
      order=namesAll.slice(by).concat(namesAll.slice(0,by))
    }else{
      order=namesAll.filter(n=>names.slice(0,2).includes(n)).reverse()
      order.splice(draw(3),0,'original')
    }
    const other=await compose(order)
    record.focus={order,sha:digest(other)}
    if(baseOnly)Object.assign(record.focus,{allMoved:true,rotation:'cyclic-v2'})
    let last
    if(cycle){
      const lastOrder=namesAll.map((n,i)=>namesAll.find(v=>v!==n && v!==order[i]))
      last=await compose(lastOrder)
      record.focus.cycle={order:lastOrder,sha:digest(last)}
      checkCycle(key,record.focus,record.purpose)
    }
    const pairs=checkFinalists(dir,names,key)
    if(pairs)record.focus.baselines=pairs
    active(dir)
    fs.writeFileSync(p+'.focus.png',other,write)
    if(last)fs.writeFileSync(p+'.cycle.png',last,write)
  }
  active(dir)
  fs.writeFileSync(p,output,write)
  fs.writeFileSync(p+'.json',JSON.stringify(record),write)
  return p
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
function reveal(file,choice,note,second=false,observation,third=false) {
  assert(note?.trim(),'Record an impression first, including a tie if appropriate')
  const dir=fs.realpathSync(path.dirname(file)),base=path.basename(file)
  assert(/^compare-[0-9a-f]{12}\.png$/.test(base))
  active(dir)
  const manifest=fs.readFileSync(child(dir,base+'.json'))
  const {key,sha,focus,purpose,manual}=JSON.parse(manifest)
  if(observation!==undefined)assert.equal(purpose,'prelocal','Only base accepts a separate observation')
  if(purpose==='prelocal'){
    assert(focus && key.length===3)
    assert.deepEqual(globalOnly(dir,active(dir),key),manual)
  }
  assert(!second||focus,'Use confirm only with a two-look comparison')
  assert.equal(digest(fs.readFileSync(child(dir,base))),sha)
  for(const {name,hash} of key) assert.equal(digest(fs.readFileSync(child(dir,name))),hash,'Candidate changed')
  if(focus){
    assert.equal(digest(fs.readFileSync(child(dir,base+'.focus.png'))),focus.sha,'Finalists sheet changed')
    const order=focus.order
    assert(order.length===3&&new Set(order).size===3&&order.includes('original'))
    if(focus.rotation){
      assert(purpose==='prelocal'&&focus.rotation==='cyclic-v2'&&key.length===3&&focus.allMoved)
      assert.deepEqual(order.slice().sort(),key.map(t=>t.name).sort())
    }else assert.deepEqual(order.filter(x=>x!=='original'),
      key.map(t=>t.name).filter(x=>x!=='original'&&order.includes(x)).reverse())
    if(purpose==='prelocal'&&focus.allMoved)
      assert(order.every((name,i)=>name!==key[i].name),'Move all three positions for the base comparison')
  }
  if(third)assert(focus?.cycle && second,'No third view in this comparison')
  if(focus?.cycle){
    checkCycle(key,focus,purpose)
    assert.equal(digest(fs.readFileSync(child(dir,base+'.cycle.png'))),focus.cycle.sha,'Third sheet changed')
  }
  const orderOf=order=>order.map(n=>key.find(t=>t.name===n))
  const cards=second?orderOf(third?focus.cycle.order:focus.order):key
  const pick=choice==='tie'||choice==='reject' ? choice : Number(choice)
  assert(typeof pick==='string'||(Number.isInteger(pick)&&pick>=1&&pick<=cards.length),
    '先按从左到右的 1 至 N 选稿，平手填 tie，全部退回填 reject')
  const choiceRecord={pick,firstLook:note,leftToRight:cards.map(t=>t.name),selected:receipt(dir,cards,pick)}
  if(observation?.trim())choiceRecord[second?'stopReason':'alternativeStrength']=observation.trim()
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
    return path.join(dir,base+'.focus.png')
  }
  if(second){
    const firstBytes=fs.readFileSync(child(dir,base+'.first.json'))
    const first=JSON.parse(firstBytes)
    assert.equal(first.manifest,digest(manifest),'Comparison changed after the first look')
    assert.deepEqual(first.leftToRight,key.map(t=>t.name))
    assert.deepEqual(first.selected,receipt(dir,key,first.pick))
    if(focus.cycle&&!third){
      const section={first:digest(firstBytes),manifest:digest(manifest),response:choiceRecord}
      active(dir)
      fs.writeFileSync(path.join(dir,base+'.second.json'),JSON.stringify(section),{mode:0o600,flag:'wx'})
      return path.join(dir,base+'.cycle.png')
    }
    const distinct=r=>!r.equalTiles?.some(pair=>pair.includes(r.pick))
    let other=choiceRecord
    if(third){
      const section=JSON.parse(fs.readFileSync(child(dir,base+'.second.json')))
      assert.equal(section.manifest,digest(manifest))
      assert.equal(section.first,digest(firstBytes),'First response changed')
      other=section.response
      assert(other.firstLook.trim())
      assert.deepEqual(other.leftToRight,focus.order)
      assert.deepEqual(other.selected,receipt(dir,orderOf(focus.order),other.pick))
    }
    const views=third?[first,other,choiceRecord]:[first,other]
    const agrees=!!first.selected && views.every(q=>q.selected?.hash===first.selected.hash && distinct(q)) &&
      (!third||new Set(key.map(t=>t.view.rgb)).size===3)
    result={...first,second:other,agrees}
    if(third)result.third=choiceRecord
    if(purpose==='prelocal'){
      result.purpose=purpose
      result.manual=manual
      result.baseChoice=agrees?first.selected.name:null
      result.note=third?'只供局部前换位看稿。三次需选同一幅且展示无重复，分歧先查原大，不计入一审。':
        '只供局部前试选。外部稿须按步骤日志另查。两次不一致先查分歧，不计入一审。'
    }
  }
  active(dir)
  fs.writeFileSync(path.join(dir,base+'.review.json'),JSON.stringify(result),{mode:0o600,flag:'wx'})
  return JSON.stringify(result)
}
function run([cmd,...args],draw=randomInt) {
  if(cmd==='reveal'||cmd==='confirm'||cmd==='complete'){
    assert(args.length===3||args.length===4,'Expected sheet, position and reason, with an optional base observation')
    return reveal(args[0],args[1],args[2],cmd!=='reveal',args[3],cmd==='complete')
  }
  const baseOnly=cmd==='base'||cmd==='cycle',focus=cmd==='focus'||baseOnly
  return compare(focus?args.shift():cmd,args,focus,baseOnly,draw,cmd==='cycle')
}
module.exports={run,active,child,globalOnly,receipt,checkCycle}
if(require.main===module) {
  Promise.resolve().then(()=>run(process.argv.slice(2))).then(value=>console.log(value))
    .catch(e=>{console.error(e.message);process.exitCode=1})
}
