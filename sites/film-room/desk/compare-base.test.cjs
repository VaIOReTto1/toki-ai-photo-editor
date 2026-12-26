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
  return {run,compare}
}

test('base moves all three displayed tiles and reverses draft order for every first order',async t=>{
  const {compare}=await fixture(t)
  const starts=new Set(),moves=new Set()
  for(let i=0;i<3;i++)for(let j=0;j<2;j++)for(let side=0;side<2;side++){
    const sheet=await compare('base',[i,j,side])
    const {key,focus}=read(sheet+'.json'), first=key.map(k=>k.name)
    starts.add(first.join())
    moves.add(first.join()+'|'+focus.order.join())
    assert.equal(focus.allMoved,true)
    assert(focus.order.every((name,n)=>name!==first[n]))
    assert.deepEqual(focus.order.filter(n=>n!=='original'),first.filter(n=>n!=='original').reverse())
    for(const [n,name] of focus.order.entries()){
      const {width,height,rgb}=key.find(k=>k.name===name).view
      const actual=await sharp(sheet+'.focus.png').extract({left:n*(width+6),top:0,width,height})
        .removeAlpha().raw().toBuffer()
      assert.equal(digest(actual),rgb)
    }
  }
  assert.equal(starts.size,6)
  assert.equal(moves.size,8)
})

test('base locks observations separately, hides the first pick and leaves disagreement unresolved',async t=>{
  const {run,compare}=await fixture(t)
  const sheet=await compare('base',[2,1])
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
  const sheet=await compare('base',[2,1])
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
