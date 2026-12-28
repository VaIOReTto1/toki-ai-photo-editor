'use strict'
const test=require('node:test')
const assert=require('node:assert/strict')
const path=require('node:path')
const fs=require('node:fs')
const manifest=require('./sliders/sources.json')
const observed=require('./sliders/observed.json')
const comparison=require('./sliders/comparison.json')
const checks=require('./sliders/checks.json')
const {inspect}=require('./sliders/checks.cjs')
const robust=require('./sliders/robust.json')
const samples=require('./sliders/samples.json')
const {sample,sets,typical}=require('./sliders/samples.cjs')
const {lightChroma,review}=require('./sliders/robust.cjs')
const {order}=require('./sliders/blind.cjs')
const {directions,score}=require('./sliders/tally.cjs')
const {inspectEffects}=require('../../../phone/meitu-effects.cjs')
const {keys}=require('../../../phone/meitu.cjs')
const {read,intersects}=require('./sliders/read.cjs')
const {measure,measureAll,collect,summarize}=require('./sliders/measure.cjs')
const {eligible,run,diffs}=require('./sliders/compare.cjs')
const trials=manifest.trials
const found=k=>observed.find(row=>row.id===k)
const unit=k=>trials.find(row=>row.id===k)
const zones=(id,name)=>found(id).zones[name]
const checkCount=(rows,field,count)=>assert.equal(new Set(rows.map(row=>row[field])).size,count)

test('count article records, file identities, scenes, comparison directions and controls separately',()=>{
  assert.equal(Object.keys(manifest.sources).length,27)
  assert.equal(Object.keys(manifest.files).length,59)
  checkCount(Object.values(manifest.files),'sha256',55)
  checkCount(trials,'id',33)
  checkCount(trials,'scene',20)
  assert.equal(trials.length,33)
  for(const [kind,n] of Object.entries({direct:14,context:11,mixed:6,null:2})){
    assert.equal(trials.filter(r=>r.kind===kind).length,n)
  }
  checkCount(trials.filter(t=>t.kind==='direct'),'control',10)
  checkCount(trials.filter(t=>t.kind==='direct'),'scene',11)
  const sourced=new Set(), files=new Set()
  for(const row of trials){
    assert(row.scene&&row.note&&row.setting&&row.platform)
    assert(keys.includes(row.control)||['splitGreen','nullDesk'].includes(row.id))
    assert.equal(row.files.length,2)
    for(const k of row.source){
      sourced.add(k)
      const doc=manifest.sources[k]
      assert.match(doc.date,/^20\d\d-\d\d-\d\d$/)
      assert.match(doc.url,/^https:\/\/(jingyan\.baidu\.com|www\.php\.cn)\/[a-z]+\/[a-f0-9]+\.html$/)
    }
    assert.notEqual(manifest.files[row.files[0]].sha256,manifest.files[row.files[1]].sha256)
    for(const [i,name] of row.files.entries()){
      files.add(name)
      const f=manifest.files[name]
      assert.match(f.sha256,/^[0-9a-f]{64}$/)
      assert.match(f.url,/^https:\/\/(?:exp-picture\.cdn\.bcebos\.com|bj\.bcebos\.com|img\.php\.cn)\/[a-zA-Z0-9/-]+\.(?:jpg|png)$/)
      for(const box of [row.box,...Object.values(row.patches)])for(const d of [0,1]){
        assert(box[d]+row.shift[d]*i>=0&&box[d+2]>14)
        assert(box[d]+row.shift[d]*i+box[d+2]<=f.size[d])
        assert(box[d]>=row.box[d]&&box[d]+box[d+2]<=row.box[d]+row.box[d+2])
      }
    }
  }
  assert.equal(sourced.size,Object.keys(manifest.sources).length)
  assert.equal(files.size,Object.keys(manifest.files).length)
})

test('same clean region in both directions, matched gradients and fixed source bins',()=>{
  assert.deepEqual(observed.map(r=>r.id),trials.map(r=>r.id))
  assert.equal(observed.flatMap(r=>Object.keys(r.zones)).length,86)
  for(const r of observed){
    assert(r.alignment[0]>=.85&&r.alignment[0]>r.alignment[1])
    assert.equal(r.grid.tones.length,4)
    assert.equal(r.grid.tones.reduce((a,b)=>a+b[0],0),r.grid.n)
    assert(r.grid.tones.every(a=>a.length===(a[0]>=40?3:1)))
    assert.deepEqual(Object.keys(r.zones),Object.keys(unit(r.id).patches))
    for(const q of [r.grid,...Object.values(r.zones)]){
      assert(q.n>=16&&q.change.length===5&&q.detail.length===4)
      assert(q.shiftY[0]<=q.change[0]&&q.change[0]<=q.shiftY[1])
    }
  }
  for(const [a,b] of [['less','more'],['green','rose'],['darken','whiten'],['warm','cold']]){
    for(const key of ['box','omit','patches'])assert.deepEqual(unit(a)[key],unit(b)[key])
    assert.equal(unit(a).files[0],unit(b).files[0])
    assert.equal(found(a).grid.n,found(b).grid.n)
    assert.deepEqual(found(a).grid.y10_50_90[0],found(b).grid.y10_50_90[0])
    for(const name of Object.keys(unit(a).patches)){
      const left=zones(a,name),right=zones(b,name)
      assert.equal(left.n,right.n)
      assert.equal(left.levels[0],right.levels[0])
      assert.equal(left.levels[2],right.levels[2])
    }
  }
})

test('negative controls and colour, luminance, position and texture counterexamples',()=>{
  assert.equal(found('nullDesk').grid.change[0],0)
  assert.deepEqual(found('nullMoon').grid.change,[0,0,0,0,0])
  assert.equal(unit('deskDark').kind,'mixed')
  assert.equal(unit('fade').kind,'mixed')
  assert.equal(unit('dots').kind,'mixed')
  assert.equal(unit('yellow').kind,'mixed')
  assert.deepEqual(zones('less','红裙').levels.slice(2),[167,66])
  assert.equal(zones('less','红裙').change[0],25.5)
  assert.equal(zones('more','红裙').change[0],-17.1)
  assert(zones('desk','纸面花纹').detail[3]<zones('desk','纸面花纹').detail[2])
  assert(zones('clouds','蓝天').detail[1]>zones('clouds','蓝天').detail[0])
  assert(zones('tie','右上蓝底').detail[1]>zones('tie','右上蓝底').detail[0])
  for(const name of ['左上','右上','左下','右下']){
    assert(zones('darken',name).change[0]<0&&zones('whiten',name).change[0]>0)
  }
  assert(found('green').grid.change[3]>0&&found('rose').grid.change[3]<0)
  assert(found('cold').grid.change[2]<0&&found('warm').grid.change[2]>0)
  assert.deepEqual(found('red').grid.change,[0,0,0,0,0])
})

test('only legible pointwise trials enter proxy checks, all use the very same observed samples',()=>{
  assert.equal(comparison.length,9)
  assert.deepEqual(comparison.map(r=>r.id),eligible(manifest).map(r=>r.id))
  checkCount(eligible(manifest),'scene',7)
  for(const r of comparison){
    const real=found(r.id)
    assert.equal(unit(r.id).kind,'direct')
    for(const [k,t] of Object.entries({grid:r.grid,...r.zones})){
      const patch=k==='grid'?real.grid:real.zones[k]
      assert.equal(t.n,patch.n)
      assert.deepEqual(t.observed,patch.change.slice(0,4))
      assert.deepEqual(Object.keys(t.models),['mild','base','strong'])
      for(const entry of Object.values(t.models))assert(entry.error.every(v=>v>=0))
      t.observed.forEach((y,i)=>{
        const band=Object.values(t.models).map(d=>d.change[i])
        assert.equal(t.outside[i],Math.round(10*Math.max(0,y-Math.max(...band),Math.min(...band)-y))/10)
      })
    }
  }
  assert.equal(comparison.find(t=>t.id==='daisies').grid.outside[1],33)
  assert.equal(comparison.find(t=>t.id==='green').grid.outside[0],28.9)
  assert.equal(comparison.find(t=>t.id==='less').zones['红裙'].models.base.change[1],-167)
  assert.throws(()=>eligible({trials:[{...unit('cliff'),setting:'不可读'}]}))
  assert.deepEqual(diffs([0,0,0],[0,0,0]),[0,0,0,0])
})

test('a shifted synthetic pair is checked numerically and the arrow is excluded even at its tips',async()=>{
  const w=124,h=146
  const frame=()=>({w,h,y:new Float32Array(w*h),data:Buffer.alloc(3*w*h)})
  const a=frame(),b=frame()
  for(let y=0;y<h-6;y++)for(let x=0;x<w-5;x++){
    const i=y*w+x,j=(y+6)*w+x+5
    a.y[i]=((x*x*43+y*171+x*y*29)%164)+12
    b.y[j]=a.y[i]+20
    for(let c=0;c<3;c++){
      a.data[3*i+c]=a.y[i]
      b.data[3*j+c]=b.y[j]
    }
  }
  const row={id:'synthetic',box:[3,5,106,127],shift:[5,6],omit:[[50,21,50,84,12]],patches:{}}
  assert(intersects(50,12,row.omit)&&intersects(50,93,row.omit)&&!intersects(64,32,row.omit))
  for(let y=21;y<=84;y++)b.y[(y+6)*w+55]=255
  const m=measure(a,b,row)
  assert.equal(m.alignment[0],1)
  assert.deepEqual(m.grid.change,[20,0,0,0,0])
  assert.throws(()=>measure(a,b,{...row,shift:[2,2]}),/Alignment/)
  assert.throws(()=>collect(a,b,row,[-1,10,20,20],2))
  assert.deepEqual(summarize([]),{n:0})
  await assert.rejects(read(__dirname,'../invalid.jpg'))
})
const folder=process.env.TOKI_MEITU_ILLUSTRATIONS
test('reversed independent views and the guess task stay separate from device measurement',()=>{
  const a=order('A'),b=order('B')
  for(const code of 'ABC'){
    const rows=order(code)
    checkCount(rows,'code',33)
    checkCount(rows,'id',33)
    checkCount(rows,'page',11)
    for(const [i,r] of rows.entries()){
      assert.equal(r.page,1+Math.floor(i/3))
      assert.equal(r.row,1+i%3)
    }
  }
  for(const t of a)assert.notEqual(t.flipped,b.find(row=>row.id===t.id).flipped)
  assert.equal(directions('+-0',true),'-+0')
  const {rows,counts,agreement}=score()
  assert.deepEqual(counts,{first:9,secondaryOnly:2,neither:3})
  assert.equal(rows.filter(r=>r.outcome!==null).length,14)
  assert.deepEqual(agreement.direct.map(q=>q.sameNonzero),[9,8,4])
  assert.deepEqual(agreement.all.map(q=>q.sameNonzero),[19,16,10])
  for(const r of rows.filter(r=>r.kind==='null'))assert.equal(r.a+r.b,'000000')
  for(const m of Object.values(agreement))for(const r of m){
    assert.equal(Object.values(r).reduce((s,x)=>s+x,0),m===agreement.all?33:14)
  }
})

test('fine tonal bins and colour-sector checks refer to original locations only',()=>{
  const get=id=>checks.find(t=>t.id===id)
  for(const r of checks){
    assert.equal(r.bands.reduce((s,b)=>s+b[2],0),found(r.id).grid.n)
    assert(r.bands.every(t=>t.length===(t[2]<40?3:4)))
    for(const [name,ranges] of Object.entries(r.patches)){
      const orig=found(r.id).zones[name]
      for(const [i,[lo,hi]] of ranges.entries())assert(orig.change[i]>=lo&&orig.change[i]<=hi)
    }
  }
  assert.deepEqual(get('red').colours.red,[0,4,1586])
  assert.deepEqual(get('less').patches['红裙'][0],[25.5,25.7])
  assert.deepEqual(get('more').patches['红裙'][0],[-17.2,-17])
  assert(get('curtain').bands[3][3]<-20&&Math.abs(get('curtain').bands[6][3])<1)
  assert.equal(get('nullMoon').colours.maxChannelChanges[0],0)
  for(const name of keys){
    const item=inspectEffects({[name]:1}).items[0]
    for(const id of item.refs){
      assert(['direct','context'].includes(unit(id).kind))
      assert.equal(unit(id).control,name)
    }
  }
})
test('the second colour check separates encoded luma from lightness and linear luminance',()=>{
  const get=id=>robust.find(t=>t.id===id)
  assert.deepEqual(robust.map(t=>t.id),trials.map(t=>t.id))
  for(const row of robust){
    assert.equal(row.grid[0],found(row.id).grid.n)
    assert.deepEqual(Object.keys(row.zones),Object.keys(found(row.id).zones))
    for(const [name,m] of Object.entries(row.zones)){
      assert.equal(m[0],zones(row.id,name).n)
      assert(m.length===4&&m.every(Number.isFinite))
    }
  }
  assert.deepEqual(lightChroma([0,0,0]),[0,0,0])
  assert.deepEqual(lightChroma([255,255,255]),[100,0,100])
  const [l,c,y]=lightChroma([128,128,128])
  assert(Math.abs(l-53.585)<.001&&c<1e-8&&Math.abs(y-21.586)<.001)
  const primary=lightChroma([255,0,0])
  assert(Math.abs(primary[0]-54.29)<.01&&Math.abs(primary[1]-106.84)<.01&&primary[2]===21.26)
  for(const id of ['less','more']){
    const [n,L,C,Y]=get(id).zones['红裙']
    const [encoded,span]=zones(id,'红裙').change
    assert(n>0&&encoded*L<0&&encoded*Y<0&&span*C>0)
    assert(get(id).zones['左脸颊'][1]*L<0)
  }
  assert(get('daisies').grid.slice(1).every(x=>x>0))
  assert(get('curtain').zones['亮帘'][1]<0)
  for(const [i,[n,raw,after]] of get('desk').paper.entries()){
    const [count,same,still]=get('nullDesk').paper[i]
    assert.equal(count,n)
    assert.equal(same,raw)
    assert(raw-after>1.8&&Math.abs(still-same)<.06)
  }
  assert.deepEqual(get('nullMoon').grid.slice(1),[0,0,0])
})
test('representative colours always come from one unmasked original point across directions',()=>{
  assert.deepEqual(samples.map(q=>q.keys),sets)
  assert.equal(samples.length,10)
  assert.equal(new Set(sets.flat()).size,14)
  assert.equal(samples.flatMap(q=>Object.keys(q.rows)).length,29)
  for(const group of samples)for(const [label,[n,x,y,hex,measures]] of Object.entries(group.rows)){
    assert.equal(hex.length,1+group.keys.length)
    assert.equal(measures.length,hex.length)
    for(const [j,raw] of hex.entries()){
      assert.match(raw,/^#[a-f0-9]{6}$/)
      const arr=Buffer.from(raw.slice(1),'hex')
      assert.deepEqual(lightChroma(arr).slice(0,2).map(v=>Math.round(v*10)/10),measures[j])
    }
    for(const id of group.keys){
      const t=unit(id)
      const bright=label==='近白区域'
      const [x0,y0,w,h]=bright?t.box:t.patches[label]
      assert.equal(n,bright?243:zones(id,label).n)
      assert(x>=x0+7&&x<x0+w-7&&y>=y0+7&&y<y0+h-7)
      assert(!intersects(x,y,t.omit))
    }
  }
  const a={p:[0,0,255]},b={p:[0,255,0]},c={p:[255,0,0]}
  assert.equal(typical([a,b,c]),a)
  assert.throws(()=>typical([]))
})
test('local article illustrations reproduce all five result files',{skip:!folder},async()=>{
  assert(fs.statSync(path.resolve(folder)).isDirectory())
  assert.deepEqual(JSON.parse(JSON.stringify(await measureAll(folder))),observed)
  assert.deepEqual(JSON.parse(JSON.stringify(await run(folder))),comparison)
  assert.deepEqual(JSON.parse(JSON.stringify(await inspect(folder))),checks)
  assert.deepEqual(JSON.parse(JSON.stringify(await review(folder))),robust)
  assert.deepEqual(await sample(folder),samples)
})
test('three object checks detect overlapping source hues without using the full frame',{skip:!folder},async()=>{
  const {measure:spotMeasure}=require('../../../phone/meitu-spots.cjs')
  const t=unit('less')
  const [a,b]=await Promise.all(t.files.map(async name=>{
    const f=await read(folder,name)
    return {data:f.data,info:{width:f.w,height:f.h},profile:'srgb'}
  }))
  const regions=Object.fromEntries(['红裙','浅粉背景','左脸颊'].map((k,i)=>{
    const [x,y,w,h]=t.patches[k]
    const rect=[(x+.25)/1000,(y+.25)/1600,(x+w-.25)/1000,(y+h-.25)/1600]
    return [['target','reference','protect'][i],{label:k,rect}]
  }))
  const m=spotMeasure(a,regions,b)
  assert.deepEqual(m.definition.map(x=>x.count),[9240,23881,1677])
  assert.deepEqual(m.colour.shared[0],{target:0,protect:0,targetCount:9236,protectCount:1540})
})
