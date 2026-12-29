'use strict'
// Offline regression tests. The read-only scripts can re-check the original public files separately.
const test=require('node:test')
const assert=require('node:assert/strict')
const path=require('node:path'),fs=require('node:fs')
const here=path.join(__dirname,'response')
const json=f=>JSON.parse(fs.readFileSync(path.join(here,f+'.json'),'utf8'))
const text=f=>fs.readFileSync(path.join(here,f),'utf8')
const catalog=require('./response/catalog.cjs')
const paths=require('./response/recordings/paths.cjs')
const audit=require('./response/recordings/audit.cjs')
const panels=json('recordings/panels'),holds=json('recordings/holds')
const {rows}=catalog.catalogue()
const close=(a,b,e=.005)=>assert(Math.abs(a-b)<=e,a+' vs '+b)
const find=id=>rows.find(r=>r.id===id)

test('conditional, mixed and short readings keep their own grade next to the best case',()=>{
  const cases=rows.filter(r=>['SEA','J','EN','TW'].includes(r.id.split('-')[0]))
  assert.equal(cases.length,16)
  assert.equal(new Set(cases.flatMap(t=>t.urls)).size,11)
  const count=type=>cases.filter(c=>c.kind===type).length
  assert.deepEqual(['direct','context','mixed'].map(count),[1,9,6])
  assert.equal(find('SEA-Gbh').kind,'direct')
  assert.equal(find('SEA-Gbl').control,'HSL-明度-绿色')
  assert.equal(find('SEA-Gbs').kind,'context')
  assert.equal(find('J-garden').tags.length,3)
  assert.deepEqual(catalog.build(rows)['-HSL-饱和度-红色'],['仅混合','J-garden'])
  assert.equal(catalog.referenceNotes(find('V-duo-1'),'-亮度'),'中途停留，有迟滞')
  assert.equal(catalog.referenceNotes(find('V-duo-4'),'+暗部'),'中途停留')
  assert.equal(catalog.referenceNotes(find('V-flower-9'),'+HSL-色相-绿色'),'中途拖过')
  assert.equal(catalog.referenceNotes(find('V-blossom-4'),'-HSL-色相-黄色'),'终点停留，起点短')
  assert.match(text('directions.md'),/TW-texture.*?（混合）/)
  assert.match(text('directions.md'),/SEA-Gbh.*?（同项截图）/)
  assert.match(text('directions.md'),/EN-tint.*?（有条件）/)
})

test('nonzero hold windows are disjoint and match observed labels, bounds and pre-existing time codes',()=>{
  const seen=new Set()
  let count=0
  for(const [clip,seq] of Object.entries(holds)){
    const p=panels[clip]
    for(const v of seq){
      const s=p.steps[v.step-1]
      assert.equal(v.control,s.control)
      assert.equal(v.zero,s.path[0][0])
      assert(s.startSamples.includes(v.zero))
      assert.equal(v.holds.filter(t=>t.kind.startsWith('end')).length,Number(s.lastReading==='held'))
      for(const t of v.holds){
        assert(t.value&&t.frames.length>=3&&(t.frames.at(-1)-t.frames[0])*5>=p.fps)
        assert.deepEqual(t.frames,t.frames.slice().sort((a,b)=>a-b))
        if(t.kind.startsWith('end'))assert(s.endSamples.every(f=>t.frames.includes(f)))
        for(const f of t.frames){
          const k=clip+'-'+f
          assert(!seen.has(k)&&f>=0&&f<p.frameCount)
          if(s.path.some(q=>q[0]===f))assert.equal(t.value,s.path.find(q=>q[0]===f)[1])
          seen.add(k)
        }
        count++
        for(const name of Object.keys(p.regions)){
          assert(v.anchor[name].length===4&&t.regions[name].length===4)
          for(const [mid,lo,hi,lastHalf,last] of [...t.regions[name],...v.base[name]]){
            assert([mid,lastHalf,last].every(q=>q>=lo&&q<=hi))
          }
        }
      }
    }
  }
  assert.deepEqual([seen.size,count],[446,68])
  assert.deepEqual(audit.audit().report,{steps:42,holds:68,ends:41,frames:446,values:67,multi:16,controls:10})
  assert.equal(audit.render(),text('recordings/path-index.md'))
  assert(!audit.render().includes('undefined'))
})

test('small spans are not a continuous response curve; compare the same clip, region and unit',()=>{
  const g=paths.compareDrift()
  assert.equal(g.length,25)
  assert.equal(g.filter(t=>!t.steps.length).length,3)
  const small=g.filter(t=>t.span<=3)
  assert.equal(small.length,15)
  assert.equal(small.filter(t=>t.steps[0]===-1).length,10)
  const {checks,totals}=paths.review()
  assert.deepEqual(totals.key.small,{pairs:15,n:47,overlap:27,gaps:[10,7,2,0],drift:7})
  assert.deepEqual(checks.key,[47,7,3,0])
  assert.deepEqual(checks.all,[101,9,3,0])
  assert.deepEqual(checks.fields,[41,7,3,0])
  const changes=paths.handovers()
  assert.deepEqual([changes.shared.length,changes.samePanel.length,changes.usable.length,changes.usable.flatMap(t=>t.rows).length],[6,2,23,148])
  const both=holds.duo.find(t=>t.step===6).holds.filter(t=>t.value===8)
  assert.equal(both.length,2)
  const compare=k=>paths.minimum(paths.distance(...both.map(x=>x.regions[k][1])))
  close(compare('blouse'),.708)
  assert.equal(Object.keys(panels.duo.regions).filter(k=>compare(k)>0).length,5)
})

test('reconstruct both ends from step increments and page changes; a return of luminance need not return colour',()=>{
  const r=paths.review().sequence
  assert.deepEqual(r[2].all,{groups:31,n:206,same:61,near:2,partial:18,cross:16,uncertain:105,uncertainNet:4})
  assert.deepEqual(r[3].all,{groups:24,n:157,same:17,near:0,partial:32,cross:20,uncertain:88,uncertainNet:0})
  for(const length of [2,3]){
    for(const g of paths.chains(length)){
      for(const row of g.rows)for(const m of row.measures){
        close(m.net.delta,[...m.own,...m.panel].reduce((n,a)=>n+a.delta,0))
        close(m.net.delta,m.deltas.reduce((n,a)=>n+a.delta,0))
        assert(m.deltas.every((v,i)=>v.low<=m.own[i].low&&v.high>=m.own[i].high))
      }
    }
  }
  const sunset=paths.chains().find(g=>g.key==='sunset'&&g.first===2)
  const [y,c]=sunset.rows.find(t=>t.place==='sky').measures
  close(y.net.delta,-.505)
  close(c.net.delta,9.941)
  assert.equal(paths.result(y.deltas,y.net),'near')
  const partial=paths.chains(3).flatMap(t=>t.rows.map(row=>row.measures[0])).filter(m=>paths.result(m.deltas,m.net)==='partial')
  assert.equal(partial.filter(m=>Math.abs(m.net.delta)>=Math.abs(m.deltas[0].delta)).length,19)
})

test('matched patches use centre texture and separate position from frame shifts',()=>{
  const a=audit.audit()
  assert.deepEqual(a.samples.map(([n,t,r])=>[n,t.n,t.y[1],r.n,r.y[1]]),[[6,189,28,65,0],[8,100,14,23,0],[10,58,10,10,0]])
  assert.equal(a.consistent.length,9)
  assert.equal(audit.threeSizes().filter(t=>!t.short).length,4)
  const Y=p=>p.gap[3]
  for(const n of [6,8,10])for(const mode of ['tone','rgb']){
    for(const p of audit.tiles(n,mode)){
      assert(p.n>=5&&p.matched[0]<=2&&p.matched[3]<=4)
      assert(mode==='tone'?p.matched[1]>=18:p.matched[2]<=5)
      assert.equal(p.gap.length,7)
      assert(p.gap.every((x,i)=>x>=p.q1090[0][i]&&x<=p.q1090[1][i]&&p.shift[i]>=0&&p.registration[i]>=0))
    }
  }
  const blouse=n=>audit.tiles(n).find(t=>t.id==='duo-3-fabric-blouse')
  assert.deepEqual([6,8,10].map(n=>blouse(n).n),[31,15,7])
  close(Y(blouse(8)),-5.107)
  assert(blouse(8).registration[3]>blouse(8).shift[3])
  assert.equal(audit.tiles(8,'rgb').filter(t=>t.key==='flower').length,21)
})

test('matching two tutorial sequences on initial RGB is not a fresh pair or a device calibration',()=>{
  const d=json('recordings/pair-scenes')
  const source=json('sea/measurements')
  for(const [k,p] of Object.entries(source.pink)){
    assert.equal(p.n,d.pink[k].n)
    close(p.added[2],d.pink[k].Y[4],.02)
  }
  const a=d.panel[16].all
  assert.equal(a.nBins,127)
  assert.equal(a.weight,23565)
  assert.equal(a.dropOne.n,32)
  assert.equal(d.panel.finer[1].nBins,717)
  for(const id of ['panel','early','late']){
    const m=d[id]
    const frames=d.frames[id]
    assert(frames.every((f,i)=>panels.flower.steps[i>>1][i%2?'endSamples':'startSamples'].includes(f)))
    for(const r of [m[16].all,m.finer[1]]){
      for(const scene of [r.flower,r.pink])for(const v of [scene.Y,scene.C]){
        close(v[1]+v[2]+v[3],v[4])
      }
      assert(Math.abs(r.gapY[4])<r.pink.offset[2]+r.flower.offset[2])
      assert(-r.gapC[4]>r.pink.offsetC[2]+r.flower.offsetC[2])
    }
    close(m.finer[1].gapY[0],0)
    close(m.finer[1].gapC[0],0)
  }
})

test('negative controls: panel choice, matching dark patches, and opposing local chroma',()=>{
  const drinks=json('drinks/measured')
  assert.equal(drinks.labels[7].brightness.red25_40_60[1],95)
  assert.equal(drinks.labels[8].exposure.red25_40_60[1],0)
  assert.equal(drinks.labels[8].flash.red25_40_60[1],276)
  const reflection=drinks.readings['左桌面反光'].dY
  assert(reflection[1]<0&&reflection[2]>0)
  assert(!rows.some(r=>r.urls.includes(drinks.article)))
  const night=json('lighting-check/measurements')
  assert.equal(night.labels['night.fix']['暗所補正'][1],231)
  for(const tag of ['自然光','ローライト','逆光'])assert.deepEqual(night.labels['night.fix'][tag],[0,0,0])
  const garden=json('garden/report')
  assert(garden.registration.other_ncc>.98&&Math.max(...garden.registration.shift_scores)<.52)
  assert.equal(garden.all.n,73574)
  const checks=json('garden/match')
  assert.equal(checks['4px-6'].n,20)
  assert(Object.values(checks).every(x=>x.gap[3]>39&&x.low[3]>33))
  const b=json('colour-check/denim_balance')[1]
  assert(b.meanAbsolute>4&&Math.abs(b.delta)<.03)
  assert.deepEqual(b.counts[1].increaseDecrease,[10332,8537])
  assert.deepEqual(json('colour-check/measured').denim.check.dots.map(x=>x.Warmth[0]),[0,4,4])
  const sea=json('sea/measurements')
  assert(sea.pairs.Acd.roi.cheek.dY<0&&sea.pairs.Acd.roi.hair.dY>0)
  assert(sea.pairs.Mde.roi.cheek.dY<0&&sea.pairs.Mde.roi.hair.dY>0)
})
