'use strict'
const {test}=require('node:test')
const assert=require('node:assert/strict')
const {inspect}=require('../../../phone/meitu-meter.cjs')
const {trials,direction,median,separate,summarize}=require('./note-study.cjs')

test('One unit is a neutral band, never a stated visual threshold',()=>{
  assert.deepEqual([-1.001,-1,0,1,1.001].map(direction),['down','small','small','small','up'])
  assert.equal(median([-1,9,5,0]),2.5)
  assert.equal(median([-7,-3,-2]),-3)
  const a={x1:5,x2:15,y1:0,y2:10}
  assert.ok(separate(a,{...a,x1:15,x2:20}))
  assert.ok(!separate(a,{...a,x1:14,x2:20}))
})

test('A negative highlight contribution can coexist with a brighter final patch',()=>{
  const data=inspect(trials.street)
  const i=data.levels.indexOf(192)
  assert.ok(data.individual.高光[i]<0)
  assert.ok(data.peeks.base.samples[i].y>data.levels[i])
  assert.ok(data.individual.对比度[data.levels.indexOf(64)]<0)
  assert.ok(data.individual.对比度[i]>0)
  const b=inspect(trials.spring)
  assert.deepEqual(b.excluded,['清晰度'])
  assert.ok(b.individual.暗部[b.levels.indexOf(64)]>0)
  assert.equal(b.individual.暗部[i],0)
})

test('Unmatched photos inform slider changes only. Overlap and opposing changes stay visible',()=>{
  const areas=(t,p)=>[t,30,p].map(y=>[y,0,0,0,0,1,0,0])
  const O=areas(20,35),ref=areas(45,35)
  const mock=(a,x,paired,apart)=>{
    const v=areas(a,x),spring={mild:v,base:v,strong:v,亮度:O,暗部:O,清晰度:v}
    return {O,spring,apart,...paired?{ref,personal:O}:{}}
  }
  const rows=[mock(45,55,true,true),mock(20,35,true,false),mock(1,90,false,true)]
  const report=summarize(rows,'spring')
  assert.equal(report.count,3)
  assert.equal(report.components.暗部.down,1)
  assert.equal(report.components.暗部.up,1)
  assert.equal(report.components.暗部.small,1)
  assert.equal(report.components.清晰度.small,3)
  assert.equal(report.distances.base.matched.n,2)
  assert.equal(report.distances.base.apart.n,1)
  assert.equal(report.distances.base.apart.targetCloserGuardFarther,1)
  assert.equal(report.distances.base.apart.medianPairError,10)
  assert.equal(report.distances.O.apart.medianPairError,12.5)
})

test('Empty disjoint subsets stay empty. Moving both luminances closer can harm both colour checks',()=>{
  const areas=(y,b)=>[y,30,y].map(v=>[v,0,b,0,0,1,0,0])
  const O=areas(40,0),ref=areas(50,0),v=areas(47,10)
  const spring={mild:v,base:v,strong:v,亮度:O,暗部:O,清晰度:v}
  const mock={O,spring,apart:false,ref,personal:O}
  const {matched,apart}=summarize([mock],'spring').distances.base
  assert.equal(matched.bothCloser,1)
  assert.equal(matched.bothYCloserRBFarther,1)
  assert.equal(matched.bothRBFarther,1)
  assert.equal(apart.n,0)
  assert.equal(apart.medianPairError,null)
  assert.throws(()=>separate({x1:0,x2:0,y1:1,y2:2},{}))
})

test('Recount alignment, original readings and disjoint pixels from archived records without photographs',()=>{
  const study=require('./note-study.json')
  const stock=require('./lightroom/stock.cjs')
  const items=stock.table()
  assert.deepEqual(study.trials,trials)
  const readCells=kind=>new Map([...new Set(items.map(t=>t.cell))].flatMap(cell=>
    stock.lines(kind+'/'+stock.pad(cell)).map(r=>[r.id,r])))
  const authors=readCells('authors'),results=readCells('reference')
  const rejected=items.filter(row=>results.get(row.id).status!=='pass').map(r=>r.id)
  assert.deepEqual(rejected,['L035','L248'])
  assert.deepEqual(rejected,study.unaligned)
  const disjoint=id=>{
    const {boxes,width,height}=authors.get(id)
    const clip=([l,t,r,b])=>[Math.floor(l/100*width),Math.floor(t/100*height),
      Math.ceil(r/100*width),Math.ceil(b/100*height)]
    const [a,,b]=boxes.map(clip)
    return Math.min(a[2],b[2])<=Math.max(a[0],b[0]) ||
      Math.min(a[3],b[3])<=Math.max(a[1],b[1])
  }
  for(const [group,size] of Object.entries({portrait:48,scene:37,mobile:51})){
    const paired=items.filter(r=>r.group===group&&!rejected.includes(r.id))
    const split=paired.filter(r=>disjoint(r.id))
    assert.equal(split.length,size)
    for(const [mode,subset] of Object.entries({matched:paired,apart:split})){
      for(const [key,version] of [['O','O'],['personal','Q']]){
        const errors=subset.map(({id})=>{
          const {reference,regions}=results.get(id)
          const diff=i=>Math.abs(regions.new[version][i][0]-reference.areas[i][0])
          return (Math.round(diff(0)*1000)+Math.round(diff(2)*1000))/2000
        })
        for(const name of Object.keys(trials)){
          const row=study[group][name]
          assert.equal(row.count,100)
          assert.equal(row.distances[key][mode].n,subset.length)
          assert.equal(row.distances[key][mode].medianPairError,median(errors))
          for(const c of Object.values(row.components))assert.equal(c.up+c.down+c.small,100)
          for(const v of Object.values(row.distances)){
            const d=v[mode]
            assert.equal(d.n,subset.length)
            assert.ok(d.bothCloser+d.bothFarther+d.targetCloserGuardFarther<=d.n)
            assert.ok(d.bothYCloserRBFarther<=Math.min(d.bothCloser,d.bothRBFarther))
          }
        }
      }
    }
  }
  for(const [id,v] of Object.entries(study.examples)){
    const {reference,regions}=results.get(id)
    assert.equal(v.apart,disjoint(id))
    for(const [label,area] of [['source',regions.new.O],['reference',reference.areas]]){
      assert.deepEqual(v[label],[area[0][0],area[2][0]])
      assert.deepEqual(v.redMinusBlue[label],[area[0][2],area[2][2]])
    }
  }
  const total=(name,version,k)=>['portrait','scene','mobile'].reduce(
    (n,g)=>n+study[g][name].distances[version].apart[k],0)
  assert.equal(total('street','base','bothCloser'),63)
  assert.equal(total('street','base','bothYCloserRBFarther'),24)
  assert.equal(total('spring','base','bothFarther'),45)
  assert.equal(total('spring','亮度','bothFarther'),24)
})

test('Compare two panels without writing pixels, including a one-pixel offset and a colour shift',()=>{
  const {compare}=require('./note-photos.cjs')
  const width=100,height=50,shift=50
  const frame={width,height,y:new Float64Array(width*height),rb:new Int16Array(width*height)}
  for(let y=0;y<height;y++)for(let x=1;x<shift;x++){
    const k=y*width+x,lum=(x*x*7+y*y*11+x*y*19)%123
    frame.y[k]=lum
    frame.y[k+shift-1]=lum+45
    frame.rb[k+shift-1]=-12
  }
  const box=[10,10,35,37]
  const copy=structuredClone(frame)
  const {anchors,areas,deltaYRange}=compare(frame,frame,{anchors:[box],areas:{field:box}},shift)
  assert.deepEqual(anchors[0].offset,[-1,0])
  assert.equal(anchors[0].best,1)
  assert.equal(areas.field[1].RB,-12)
  assert.ok(deltaYRange.field[0]<=45&&deltaYRange.field[1]>=45)
  assert.deepEqual(frame,copy)
})

test('Published illustrations are kept separate and their directional checks survive horizontal uncertainty',()=>{
  const docs=require('./note-photos.json')
  const {shop,dinner}=docs
  assert.equal(new Set(docs.fileHashes).size,3)
  assert.ok(shop.anchors.every(x=>x.offset[0]===0&&x.offset[1]===0))
  assert.ok(dinner.anchors.every(x=>x.offset[0]===-1&&x.offset[1]===0))
  assert.ok(shop.areas.sleeve[1].p90p10<shop.areas.sleeve[0].p90p10)
  assert.ok(shop.areas.bow[1].p90p10>shop.areas.bow[0].p90p10)
  assert.ok(dinner.deltaYRange.cheek[0]-dinner.deltaYRange.arm[1]>39)
  const gap=i=>Math.abs(dinner.areas.cheek[i].Y-dinner.areas.wall[i].Y)
  assert.ok(gap(0)<1.5 && gap(1)>78)
  assert.ok(dinner.deltaYRange.wall[0]>-4&&dinner.deltaYRange.wall[1]<0)
  for(const item of [shop,dinner]){
    for(const [key,[a,b]] of Object.entries(item.areas)){
      const v=Math.round((b.Y-a.Y)*100)/100
      assert.ok(v>=item.deltaYRange[key][0]&&v<=item.deltaYRange[key][1])
    }
  }
})
