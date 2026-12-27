'use strict'
const assert=require('node:assert/strict'),test=require('node:test')
const {names,fields,blank,table,check,toStudio}=require('./settings.cjs')
const {impact}=require('./process.cjs')
const {stamp,lock}=require('./studio.cjs')
const {chart}=require('./probe.cjs')

test('phone table has all 15 in the requested order, explicit zeroes, signed positives, no invented settings',()=>{
  const a=blank(), b=blank()
  a.name='甲';b.name='乙'
  a.ios.曝光=4
  b.ios.高光=-17
  a.pixels=[900,1200]
  b.aspect='4:5'
  const rows=table([a,b]).split('\n')
  assert.equal(rows.length,19)
  assert.equal(rows[0],'| 调节参数 | ① 甲 | ② 乙 |')
  assert.equal(rows[2],'| 曝光 | +4 | 0 |')
  assert.equal(rows[4],'| 高光 | 0 | -17 |')
  assert.equal(rows[17],'| 滤镜 | 无 | 无 |')
  assert.equal(rows[18],'| 裁剪比例 | 3:4（原幅） | 4:5 |')
  assert.equal(rows.slice(2,17).map(s=>s.split('|')[1].trim()).join(' '),
    '曝光 鲜明度 高光 阴影 对比度 亮度 黑点 饱和度 自然饱和度 色温 色调 锐度 清晰度 噪点消除 晕影')
  assert.equal((rows.slice(2,17).join('').match(/ 0 /g)||[]).length,28)
  assert.throws(()=>table([]))
  assert.throws(()=>table([{...a,name:'a|b'}]))
  delete a.ios.色调
  assert.throws(()=>table([a]))
})

test('no numerical copy, exposure EV independent and vignette direction explicit',()=>{
  const r={...blank(),name:'试验',reason:'质检',translation:'独立定值'}
  r.ios.曝光=17
  assert.throws(()=>toStudio(r))
  r.studio.曝光=17
  assert.throws(()=>toStudio(r))
  Object.assign(r.studio,{曝光:.11,鲜明度:-20,晕影:17,清晰度:4})
  const {ios,controls}=toStudio(r)
  assert.equal(Object.keys(controls).length,15)
  assert.equal(ios.曝光,17);assert.equal(controls['light.exposure'],.11)
  assert.equal(controls['light.brilliance'],-20);assert.equal(controls['light.brightness'],0)
  assert.equal(controls['effects.vignette'],-17)
  assert.equal(controls['effects.definition'],4)
  for(const [key,val] of [['锐度',-1],['清晰度',-1],['噪点消除',-1],['对比度',null],['色温',.1],['色调','0'],['阴影',101]])
    assert.throws(()=>check({...r.ios,[key]:val}))
  assert.throws(()=>toStudio({...r,aspect:'4:5'}))
  assert.throws(()=>toStudio({...r,filter:'鲜明'}))
  assert.equal(new Set(fields).size,names.length)
})

test('previous synthetic run is traceable to the same source and chart',()=>{
  const q=require('./measurements.json'),s=q.stats
  assert.equal(q.chart,stamp(chart().raw));assert.equal(q.env.source,lock.commit)
  assert.equal(q.hardwareReference,false)
  assert.equal(Object.keys(s).length,21)
  assert.equal(s.zero.max,0)
  assert.equal(s.repeat.output,s.zero.output)
  for(const k of fields){assert.ok(s[k].changed);assert.deepEqual(Object.keys(s[k].settings),[k])}
  assert.ok(s.stack.drop>1)
  assert.equal(s.relaxed.drop,0)
  assert.ok(s['effects.vignette'].grey[0]>16)
  assert.ok(s.cornersMinus.grey[0]<16)
  assert.ok(s['detail.sharpness'].grain>s.zero.grain)
  assert.ok(s['detail.noise'].grain<s.zero.grain)
})

test('no format-only export, mask leaks or full-frame locals',()=>{
  const a=Buffer.from([0,0,0,128,128,128]),b=Buffer.from([0,0,0,128,127,128])
  assert.throws(()=>impact(a,a))
  assert.throws(()=>impact(a,b,[255,0]))
  assert.throws(()=>impact(a,b,[255,255]))
  assert.equal(impact(a,b,[0,128]).protectedPixels,1)
})

test('the width of the patch and the light around it both matter',()=>{
  const q=require('./surround.json')
  const {build,probe}=require('./surround.cjs')
  assert.equal(q.env.source,lock.commit)
  assert.equal(q.hardwareReference,false)
  assert.deepEqual(q.data.map(v=>v.size),[8,48,144])
  for(const {size,input,rows}of q.data){
    const raw=build(size)
    assert.equal(input,stamp(raw))
    const {output,...measured}=rows.neutral
    assert.equal(output,input)
    assert.deepEqual(probe(raw,size),measured)
    for(const x of rows.exposure.centre)assert.equal(new Set(x).size,1)
    assert.deepEqual(Object.keys(rows),Object.keys(q.trials))
  }
  const [tiny,,large]=q.data
  const spread=t=>Math.max(...t)-Math.min(...t)
  assert.ok(spread(tiny.rows.brilliance.centre[1])>spread(large.rows.brilliance.centre[1]))
  assert.ok(spread(large.rows.stack.insideEdge[1])>spread(large.rows.stack.centre[1]))
})

test('the saved full-resolution run preserves orientation, colour and the local protection perimeter',()=>{
  const {original,global,local}=require('./full-size.json')
  assert.deepEqual(original.dimensions,[6240,4160])
  assert.equal(original.orientation,6)
  assert.equal(global.values.engine.source,lock.commit)
  assert.ok(global.values.neutralExact)
  for(const q of [global,local]){
    assert.ok(q.output.readback && q.output.upright)
    assert.deepEqual(q.output.dimensions,[4160,6240])
    assert.equal(q.output.colour,original.icc)
  }
  assert.equal(global.values.stats.pixels,4160*6240)
  assert.equal(local.values.report.pixels,4160*6240)
  assert.equal(local.values.report.protectedPixels,6520800)
  assert.equal(local.values.report.feather,12923040)
  assert.ok(local.values.report.changed>0 && local.values.blendError<=1)
  const q=local.values.observations
  assert.deepEqual(q.before.protect,q.after.protect)
  assert.deepEqual(global.values.observations.after.protect.meanY,q.before.protect.meanY)
  assert.equal(global.values.stats.newWhiteChannels,1051059)
  assert.ok(global.values.check.ranges.every(r=>r.rightWhitePlateau===0))
  assert.equal(local.values.report.newWhiteChannels,0)
})

test('a new channel at an endpoint is distinct from a new solid colour or a departure',()=>{
  const {endpoints}=require('./process.cjs')
  const a=Buffer.from([254,127,8, 240,240,255, 0,2,3, 255,255,255, 0,0,0, 0,255,30])
  const b=Buffer.from([255,126,7, 255,255,255, 0,0,0, 245,255,250, 0,0,0, 255,0,30])
  const r=endpoints(a,b,3)
  assert.deepEqual(r.high,{enteredRGB:[3,1,0],exitedRGB:[1,1,1],touchedPixels:3,newSolidPixels:1})
  assert.deepEqual(r.low,{enteredRGB:[0,2,1],exitedRGB:[1,0,0],touchedPixels:2,newSolidPixels:1})
  assert.deepEqual(impact(a,b).limits,r)
  const w=endpoints(a,b,3,{x1:1,x2:2,y1:0,y2:2})
  assert.equal(w.count,2)
  assert.deepEqual(w.high.enteredRGB,[1,1,0])
  assert.equal(w.low.touchedPixels,0)
  assert.equal(w.low.newSolidPixels,0)
  assert.throws(()=>endpoints(a,b,3,{x2:4}))
  assert.throws(()=>endpoints(a,b,4))
})

test('the second full run reproduces the first exactly and accounts separately for newly clipped channels',()=>{
  const old=require('./full-size.json'),r=require('./full-size-recheck.json')
  assert.deepEqual(JSON.parse(JSON.stringify(r,(k,v)=>k==='limits'?undefined:v)),old)
  for(const values of [r.global.values,r.local.values]){
    const report=values.stats||values.report
    const {count,high,low}=report.limits
    assert.equal(count,25958400)
    for(const [side,value] of [[high,report.newWhiteChannels],[low,report.newBlackChannels]]){
      assert.equal(side.enteredRGB.reduce((a,b)=>a+b),value)
      assert.ok(value>=side.touchedPixels&&value<=3*side.touchedPixels)
      assert.ok(side.newSolidPixels<=side.touchedPixels)
    }
    for(const role of ['target','reference','protect']){
      const m=values.observations
      const sizes=m.definition.find(t=>t.role===role)
      assert.equal(m.limits[role].count,sizes.count)
    }
  }
  assert.equal(r.global.values.stats.newWhiteChannels,1051059)
  const limit=r.global.values.stats.limits.high
  assert.deepEqual(limit.enteredRGB,[752882,298177,0])
  assert.equal(limit.touchedPixels,1049985)
  assert.equal(limit.newSolidPixels,0)
  assert.equal(limit.enteredRGB[0]+limit.enteredRGB[1]-limit.touchedPixels,1074)
  assert.deepEqual(r.global.values.observations.limits.target.high.enteredRGB,[89616,0,0])
  assert.deepEqual(r.local.values.observations.limits.target.high.exitedRGB,[89616,0,0])
  assert.equal(r.global.values.observations.limits.protect.high.touchedPixels,211227)
  assert.equal(r.local.values.report.limits.high.touchedPixels,0)
  for(const side of ['high','low']){
    const events=r.local.values.observations.limits.protect[side]
    assert.equal(events.touchedPixels,0)
    assert.deepEqual(events.exitedRGB,[0,0,0])
    assert.deepEqual(events.enteredRGB,[0,0,0])
  }
})
