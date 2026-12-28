'use strict'
const test=require('node:test')
const assert=require('node:assert/strict')
const sharp=require('sharp')
const {measure,report,run}=require('./meitu-spots.cjs')
const areas={
  target:{label:'衣褶',rect:[0,0,1/3,1]},
  reference:{label:'亮路',rect:[1/3,0,2/3,1]},
  protect:{label:'路面阴影',rect:[2/3,0,1,1]}
}
const gray=n=>[n,n,n]
const raw={width:6,height:1,channels:3}
const image=pixels=>({data:Buffer.from(pixels.flat()),info:raw,profile:'srgb'})
const a=image([gray(70),gray(90),gray(180),gray(200),gray(20),gray(40)])
const b=image([gray(90),gray(110),gray(180),gray(200),gray(90),gray(90)])
const encode=frame=>sharp(frame.data,{raw}).png().toBuffer()
test('read-only observation records a shadow losing separation while the intended area improves',()=>{
  const prior=Buffer.from(a.data)
  const initial=measure(a,areas)
  assert.equal(initial.change,null)
  assert.equal(initial.after,null)
  assert.match(report(initial),/只有原片/)
  assert.equal(initial.source.protect.meanY,30)
  const result=measure(a,areas,b)
  assert.equal(result.source.target.meanY,80)
  assert.equal(result.change.target.meanY,20)
  assert.equal(result.change.reference.meanY,0)
  assert.equal(result.change.protect.meanY,60)
  assert.equal(result.after.gaps['target-protect'].meanY,10)
  assert.equal(result.source.gaps['target-protect'].meanY,50)
  assert.equal(result.change.protect.sourceBandGap,-20)
  assert.match(report(result),/衣褶 减 路面阴影　Y 差 50 → 10/)
  assert.deepEqual(a.data,prior)
})
test('one channel can reach 255 without a face turning solid white',()=>{
  const c=image([[255,100,100],gray(255),gray(10),gray(0),gray(35),gray(25)])
  const m=measure(a,areas,c)
  assert.deepEqual(m.limits.target.high.enteredRGB,[2,1,1])
  assert.equal(m.limits.target.high.newSolidPixels,1)
  assert.equal(m.limits.reference.low.newSolidPixels,1)
  assert.equal(m.after.protect.sourceBandGap,-10)
  const same=measure(b,areas,b)
  assert.equal(same.source.protect.sourceBandGap,null)
  assert.match(report(same),/无法分组/)
  assert.equal(measure({...c,profile:'p3'},areas).source.target.p10,135)
})
test('bad regions, layers of unverified metadata and nonmatching files stop comparisons',()=>{
  for(const r of [null,{},[],{...areas,misc:1},{...areas,protect:areas.reference},
     ...['','注\n释',' 衣褶'].map(label=>({...areas,target:{...areas.target,label}})),
     ...[[0,0,0,0],[NaN,0,1,1],[1/3,0,2/3,1],[0,0,1,1.3],null].map(rect=>({...areas,target:{...areas.target,rect}}))])
    assert.throws(()=>measure(a,r))
  for(const change of [{profile:'p3'},{icc:Buffer.from('different')},{data:Buffer.alloc(5)},{info:{width:1,height:6}}])
    assert.throws(()=>measure(a,areas,{...b,...change}))
  assert.throws(()=>measure({...a,profile:'unknown'},areas))
})
test('CLI requires confirmation of matching scene geometry and decodes SDR data only',async()=>{
  const data={areas:JSON.stringify(areas),a:await encode(a),b:await encode(b),
    alpha:await sharp(a.data,{raw}).ensureAlpha().png().toBuffer()}
  const read=k=>data[k],cmd=['srgb','areas','a']
  assert.match(await run(cmd,read),/只有原片/)
  assert.equal(await run([...cmd,'--aligned','b'],read),report(measure(a,areas,b)))
  assert.match(await run(['--help'],read),/--aligned/)
  for(const args of [[...cmd,'b'],[...cmd,'--unknown','b'],[...cmd,'--aligned'],['srgb','areas','alpha'],['p3','areas','a']])
    await assert.rejects(run(args,read))
})
