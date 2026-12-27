const test=require('node:test')
const assert=require('node:assert/strict')
const {createHash}=require('node:crypto')
const fs=require('node:fs')
const os=require('node:os')
const path=require('node:path')
const sharp=require('sharp')
const digest=data=>createHash('sha256').update(data).digest('hex')
const read=file=>JSON.parse(fs.readFileSync(file))
const write=(file,value)=>fs.writeFileSync(file,JSON.stringify(value))
const cli=require('./compare.cjs')

async function fixture(t,identical=false){
  const root=fs.mkdtempSync(path.join(os.tmpdir(),'desk-base-'))
  t.after(()=>fs.rmSync(root,{recursive:true,force:true}))
  const dir=path.join(root,'test','image')
  fs.mkdirSync(dir,{recursive:true})
  const tile=(background,compressionLevel)=>sharp({create:{width:12,height:8,channels:3,background}})
    .png({compressionLevel}).toBuffer()
  const original=await tile('#304060',6)
  fs.writeFileSync(path.join(dir,'original'),original)
  write(path.join(dir,'info.json'),{sha:digest(original),expires:Date.now()/1000+3600})
  write(path.join(dir,'vision.json'),{})
  for(const [name,background,level] of [['a.png','#206090',0],['b.png',identical?'#206090':'#703060',9]]){
    const image=await tile(background,level)
    fs.writeFileSync(path.join(dir,name),image)
    write(path.join(dir,name+'.proof.json'),{
      source:digest(original),output:digest(image),vision:digest('{}'),direction:null,
      recipe:{global:{level},layers:[]},trace:{steps:[{values:{level}}]}
    })
  }
  const previous=process.env.TOKI_ROLLS
  process.env.TOKI_ROLLS=root
  t.after(()=>{
    if(previous===undefined)delete process.env.TOKI_ROLLS
    else process.env.TOKI_ROLLS=previous
  })
  function run(args,draws){
    return cli.run(args,draws ? n=>{
      const v=draws.shift()
      assert(Number.isInteger(v)&&v>=0&&v<n)
      return v
    } : undefined)
  }
  const compare=(mode,draws)=>run([...(mode?[mode]:[]),dir,'a.png','b.png'],draws)
  return {dir,run,compare}
}

test('base moves every tile and gives each candidate an equal chance of every position',async t=>{
  const {compare}=await fixture(t)
  const starts=new Set(),moves=new Set(),counts=new Map()
  for(let i=0;i<3;i++)for(let j=0;j<2;j++)for(let side=0;side<2;side++){
    const sheet=await compare('base',[i,j,side])
    const {key,focus}=read(sheet+'.json'), first=key.map(k=>k.name)
    starts.add(first.join())
    moves.add(first.join()+'|'+focus.order.join())
    assert.equal(focus.allMoved,true)
    assert(focus.order.every((name,n)=>name!==first[n]))
    assert.equal(focus.rotation,'cyclic-v2')
    for(const [idx,file]of focus.order.entries())counts.set(file+idx,1+(counts.get(file+idx)||0))
    for(const [n,name] of focus.order.entries()){
      const {width,height,rgb}=key.find(k=>k.name===name).view
      const actual=await sharp(sheet+'.focus.png').extract({left:n*(width+6),top:0,width,height})
        .removeAlpha().raw().toBuffer()
      assert.equal(digest(actual),rgb)
    }
  }
  assert.equal(starts.size,6)
  assert.equal(moves.size,12)
  assert.equal(counts.size,9)
  assert([...counts.values()].every(v=>v===4))
})

test('base locks observations separately, hides the first pick and leaves disagreement unresolved',async t=>{
  const {run,compare}=await fixture(t)
  const sheet=await compare('base',[2,1,0])
  const strength='另一稿保住了白袖褶皱', stop='颊部已可读，继续抬亮会吃掉袖口纹理'
  assert.equal(run(['reveal',sheet,'2','第一眼看面颊',strength]),sheet+'.focus.png')
  assert.equal(read(sheet+'.first.json').alternativeStrength,strength)
  const result=JSON.parse(run(['confirm',sheet,'1','换位后留白袖',stop]))
  assert.equal(result.alternativeStrength,strength)
  assert.equal(result.second.stopReason,stop)
  assert.equal(result.agrees,false)
  assert.equal(result.baseChoice,null)
  assert.deepEqual(read(sheet+'.review.json'),result)
})

test('older prelocal manifests with a fixed original still work, marked ones require all moves',async t=>{
  const {run,compare}=await fixture(t)
  const sheet=await compare('focus',[2,1,0]), manifest=read(sheet+'.json')
  assert.equal(manifest.focus.order[0],'original')
  assert.equal(manifest.focus.allMoved,undefined)
  Object.assign(manifest,{purpose:'prelocal',manual:[]})
  manifest.focus.allMoved=true
  write(sheet+'.json',manifest)
  assert.throws(()=>run(['reveal',sheet,'2','first']),/Move all three positions/)
  delete manifest.focus.allMoved
  write(sheet+'.json',manifest)
  run(['reveal',sheet,'2','first'])
  const review=JSON.parse(run(['confirm',sheet,'3','again']))
  assert.equal(review.baseChoice,'a.png')
  assert.equal(review.alternativeStrength,undefined)
  assert.equal(review.second.stopReason,undefined)
})

test('matching display pixels still cannot win twice, even with different file bytes',async t=>{
  const {run,compare}=await fixture(t,true)
  const sheet=await compare('base',[2,1,0])
  run(['reveal',sheet,'2','first'])
  const result=JSON.parse(run(['confirm',sheet,'3','again']))
  assert.equal(result.selected.hash,result.second.selected.hash)
  assert.deepEqual(result.equalTiles,[[2,3]])
  assert.deepEqual(result.second.equalTiles,[[1,3]])
  assert.equal(result.baseChoice,null)
})

test('ordinary and focus reviews keep the old interface and behavior',async t=>{
  const {run,compare}=await fixture(t)
  for(const mode of ['', 'focus']){
    const sheet=await compare(mode,[2,1,0])
    assert.throws(()=>run(['reveal',sheet,'2','first','extra']),/Only base/)
    const first=run(['reveal',sheet,'2','first'])
    const result=JSON.parse(mode?run(['confirm',sheet,'3','again']):first)
    assert.equal(result.selected.name,'a.png')
    assert.equal(result.agrees,mode?true:undefined)
    assert.equal(result.baseChoice,undefined)
  }
})

test('matching JPEG and decoded PNG tiles cannot differ by shrink-on-load',async t=>{
  const {dir,run}=await fixture(t), raw={width:1600,height:1024,channels:3}
  const chart=Buffer.alloc(raw.width*raw.height*raw.channels)
  for(let i=0;i<chart.length;i++)chart[i]=((i%53)*31+Math.floor(i/99)*23)%256
  const jpg=await sharp(chart,{raw}).jpeg({quality:95,chromaSubsampling:'4:4:4'}).toBuffer()
  const png=await sharp(jpg).png().toBuffer()
  const original=await sharp(jpg).png({compressionLevel:0}).toBuffer()
  fs.writeFileSync(path.join(dir,'original'),original)
  fs.writeFileSync(path.join(dir,'a.jpg'),jpg)
  fs.writeFileSync(path.join(dir,'decoded.png'),png)
  write(path.join(dir,'info.json'),{sha:digest(original),expires:Date.now()/1000+3600})
  const sheet=await run([dir,'a.jpg','decoded.png'])
  const {key,sampling}=read(sheet+'.json')
  assert.equal(new Set(key.map(k=>k.hash)).size,3)
  assert.equal(sampling,'upright-full-srgb-then-fit')
  assert.equal(new Set(key.map(k=>k.view.rgb)).size,1)
})

test('the other phone finalist must be compared with its own unchanged baseline',async t=>{
  const {dir,run}=await fixture(t)
  async function file(name,background,phase,basis){
    const image=await sharp({create:{width:12,height:8,channels:3,background}}).png().toBuffer()
    const log=path.join(dir,name+'.steps.json')
    fs.writeFileSync(path.join(dir,name),image)
    write(log,{result:digest(image),workflow:'phone-v1',phase,
      steps:basis?[{parameters:{basis}},{}]:[]})
    return {base:name,baseHash:digest(image),journal:digest(fs.readFileSync(log))}
  }
  const baseA=await file('ga.png','#207090','global')
  const baseB=await file('gb.png','#207099','global')
  await file('la.png','#207190','local',baseA)
  await file('lb.png','#207199','local',baseB)
  const tryPair=(...extra)=>run(['focus',dir,'la.png','lb.png',...extra])
  await assert.rejects(tryPair('ga.png'),/matching global baseline/)
  await assert.rejects(tryPair('gb.png','ga.png'),/order of the two global baselines/)
  const sheet=await tryPair('ga.png','gb.png')
  assert.deepEqual(read(sheet+'.json').focus.baselines,{'la.png':'ga.png','lb.png':'gb.png'})
  fs.appendFileSync(path.join(dir,'gb.png.steps.json'),'\n')
  await assert.rejects(tryPair('ga.png','gb.png'),/Baseline journal changed/)
})

test('external local operations cannot enter the global-only decision',async t=>{
  const {dir,run}=await fixture(t)
  const src=read(path.join(dir,'info.json')).sha
  const data=await sharp({create:{width:12,height:8,channels:3,background:'#208500'}}).png().toBuffer()
  fs.writeFileSync(path.join(dir,'manual.png'),data)
  const compare=()=>run(['base',dir,'manual.png','a.png'])
  for(const patch of [{phase:'local'},{steps:[{action:'local',decision:'keep'}]}]){
    write(path.join(dir,'manual.png.steps.json'),{source:src,result:digest(data),...patch})
    await assert.rejects(compare(),/local edit cannot be used/)
  }
})

async function planned(t,duplicate=false){
  const ctx=await fixture(t,duplicate)
  const f=name=>path.join(ctx.dir,name)
  const {sha}=read(f('info.json')),trial={regions:{}}
  write(f('vision.json'),{photo:{sha},trial})
  write(f('photo-plan.json'),{source:{sha,pixels:[12,8]},trial})
  for(const name of ['a','b']){
    const file=f(name+'.png.proof.json')
    write(file,{...read(file),vision:digest(fs.readFileSync(f('vision.json')))})
  }
  return {...ctx,verify:require('./base-evidence.cjs').check}
}
test('optional third sheet rotates all three pixels through all positions without returning early results',async t=>{
  const {run,compare,verify}=await planned(t)
  for(let i=0;i<3;i++)for(let j=0;j<2;j++)for(let side=0;side<2;side++){
    const sheet=await compare('cycle',[i,j,side])
    const {key,focus}=read(sheet+'.json')
    const orders=[key.map(q=>q.name),focus.order,focus.cycle.order]
    const name=['a.png','b.png','original'][(i+j+side)%3]
    for(let k=0;k<3;k++){
      const view=key.find(x=>x.name===orders[2][k]).view
      const rgb=await sharp(sheet+'.cycle.png').extract({left:k*(view.width+6),top:0,width:view.width,height:view.height})
        .removeAlpha().raw().toBuffer()
      assert.equal(view.rgb,digest(rgb))
      assert.equal(new Set(orders.map(row=>row[k])).size,3)
    }
    const pick=n=>String(1+orders[n].indexOf(name))
    assert.equal(run(['reveal',sheet,pick(0),'first']),sheet+'.focus.png')
    assert.throws(()=>run(['complete',sheet,'1','early']))
    assert.equal(run(['confirm',sheet,pick(1),'second']),sheet+'.cycle.png')
    assert.equal(fs.existsSync(sheet+'.review.json'),false)
    assert.throws(()=>verify(sheet),/visual choices/)
    assert.throws(()=>run(['confirm',sheet,'2','overwrite']),/EEXIST/)
    const result=JSON.parse(run(['complete',sheet,pick(2),'third','a reason to stop']))
    assert.equal(result.third.stopReason,'a reason to stop')
    assert.equal(result.baseChoice,name)
    assert.equal(result.agrees,true)
    assert.equal(verify(sheet).decision,digest(fs.readFileSync(sheet+'.review.json')))
  }
})

test('third position cannot override an earlier split, tie, rejection or duplicate on screen',async t=>{
  const {run,compare,verify}=await planned(t)
  const pair=await compare('base',[2,1,0])
  assert.throws(()=>run(['complete',pair,'1','unexpected']),/No third/)
  for(const positions of [['2','3','2'],['2','2','1'],['1','3','1'],['tie','3','1'],['2','reject','1'],['2','3','tie']]){
    const p=await compare('cycle',[2,1,0])
    run(['reveal',p,positions[0],'first'])
    run(['confirm',p,positions[1],'second'])
    const out=JSON.parse(run(['complete',p,positions[2],'third']))
    assert.equal(out.baseChoice,null)
    assert.equal(out.agrees,false)
    verify(p)
  }
  const dup=await planned(t,true)
  const sheet=await dup.compare('cycle',[2,1,0])
  dup.run(['reveal',sheet,'2','first'])
  dup.run(['confirm',sheet,'3','second'])
  assert.equal(JSON.parse(dup.run(['complete',sheet,'1','third'])).baseChoice,null)
  dup.verify(sheet)
})
test('a changed final tile or modified middle record invalidates a three-position check',async t=>{
  const {run,compare,verify}=await planned(t)
  const sheet=await compare('cycle',[2,1,0])
  run(['reveal',sheet,'2','first'])
  run(['confirm',sheet,'3','second'])
  run(['complete',sheet,'1','third'])
  const saved=read(sheet+'.second.json')
  write(sheet+'.second.json',{...saved,response:{...saved.response,firstLook:'different'}})
  assert.throws(()=>verify(sheet),/Second response changed/)
  write(sheet+'.second.json',saved)
  fs.appendFileSync(sheet+'.cycle.png','x')
  assert.throws(()=>verify(sheet))
  assert.throws(()=>run(['complete',sheet,'1','new']),/Third sheet/)
})
