'use strict'
const assert=require('node:assert/strict')
const test=require('node:test')
const {measure,core}=require('./edges.cjs')
const rgb=(...values)=>Buffer.from(values.flatMap(v=>typeof v==='number'?[v,v,v]:v))

test('track the original white core, a global change, a local rim and coordinates in separate windows',()=>{
  const raw=rgb(255,255,240,0,255,255,230,0)
  const global=rgb(246,246,232,0,246,246,222,0)
  const local=rgb(246,246,214,0,246,246,217,0)
  const regions={protect:{label:'left',rect:[0,0,.5,1]},reference:{label:'outside',rect:[.5,0,1,1]},
    target:{label:'narrow',rect:[.25,0,.75,.5]}}
  assert.deepEqual([...core(raw,4,2)],[1,1,0,0,1,1,0,0])
  const first=measure(raw,raw,global,4,2,'srgb',regions)
  const second=measure(raw,global,local,4,2,'srgb',regions)
  assert.equal(first.all.fromBase,null)
  assert.equal(first.all.fromInput.narrower,2)
  assert.equal(first.all.fromInput.whiteAfter,0)
  assert.equal(first.all.fromInput.meanGapBefore,20)
  assert.equal(first.all.fromInput.meanGapAfter,19)
  assert.equal(second.all.fromBase.core,0)
  assert.deepEqual(second.all.fromInput,{core:4,whiteBefore:0,whiteAfter:0,eligible:2,affected:2,
    fixedCoreDarkerNeighbor:2,wider:2,narrower:0,equalGap:0,reversed:0,
    strongestOuterDrop:{core:[1,0],neighbor:[2,0],drop:18},meanGapBefore:19,meanGapAfter:30.5})
  assert.equal(second.target.fromInput.core,1)
  assert.equal(second.target.fromInput.affected,1)
  assert.equal(second.protect.fromInput.core,4)
  assert.equal(second.protect.fromInput.eligible,0)
  assert.equal(second.reference.fromInput.core,0)
  assert.equal(second.protect.fromInput.meanGapBefore,null)
  assert.equal(second.all.adjacent.all.pairs,10)
  assert.equal(second.all.adjacent.bright.pairs,7)
  assert.equal(second.protect.adjacent.all.meanStepBefore,second.protect.adjacent.all.meanStepAfter)
})
test('a new white core can appear at the global step and a rim can even reverse direction',()=>{
  const a=rgb(240,245,230,242,247,230),b=rgb(255,255,245,255,255,245)
  const c=rgb(245,245,250,245,245,235)
  const step=measure(a,b,c,3,2,'srgb').all
  assert.equal(step.fromInput.core,0)
  assert.equal(step.fromBase.affected,2)
  assert.equal(step.fromBase.reversed,1)
  assert.equal(step.fromBase.equalGap,1)
  assert.equal(step.fromBase.meanGapBefore,10)
  assert.equal(step.fromBase.meanGapAfter,2.5)
  assert.equal(step.fromBase.fixedCoreDarkerNeighbor,0)
  assert.equal(step.fromBase.strongestOuterDrop,null)
})
test('bright pair membership is stable, RGB merging and one-code rounding are distinct from white cores',()=>{
  const a=rgb(225,224,192,140,140),b=rgb(180,179,[171,165,170],131,131)
  const c=rgb(160,160,160,120,119)
  const {adjacent,fromInput}=measure(a,b,c,5,1,'p3').all
  assert.equal(fromInput.core,0)
  assert.equal(adjacent.bright.pairs,2)
  assert.equal(adjacent.bright.merged,2)
  assert.equal(adjacent.bright.mergedByOne,1)
  assert.equal(adjacent.all.separated,1)
  assert.equal(adjacent.all.distinctBefore,3)
  assert.equal(adjacent.bright.meanStepAfter,0)
  assert.deepEqual(adjacent.all.strongestMerge,{first:[1,0],second:[2,0],maxChannelDifference:14})
  assert.notEqual(adjacent.bright.meanStepBefore,measure(a,b,c,5,1,'srgb').all.adjacent.bright.meanStepBefore)
  const d=rgb(0)
  assert.equal(measure(d,d,d,1,1,'srgb').all.adjacent.all.meanStepBefore,null)
  assert.throws(()=>measure(d,a,a,1,1,'srgb'))
  assert.throws(()=>measure(d,d,d,1,1,'p3?'))
  assert.throws(()=>measure(d,d,d,1,1,'srgb',{protect:{}}))
})

test('exact full-size counts with known white borders and lost one-level and 12-level separations',
  {skip:!process.env.TOKI_EDGE_STRESS},()=>{
  const w=6240,h=4160,repeat=w*h/8
  // Each row starts with a 2-wide white column, repeated every eight pixels.
  // Baseline: merge only the 245/244 pair. Local: reduce the white neighbor
  // and remove a separate 12-level gap. Pin the last column of each block.
  const raw=Buffer.alloc(w*h*3,rgb(255,255,245,244,120,132,180,200))
  const base=Buffer.alloc(w*h*3,rgb(255,255,244,244,120,132,180,200))
  const trial=Buffer.alloc(w*h*3,rgb(255,255,219,244,126,126,180,200))
  const regions={target:{label:'boundary',rect:[0,0,4/w,1]},reference:{label:'dark',rect:[4/w,0,6/w,1]},
    protect:{label:'unchanged',rect:[6/w,0,8/w,1]}}
  const first=measure(raw,raw,base,w,h,'srgb',regions)
  const last=measure(raw,base,trial,w,h,'srgb',regions)
  const a=first.all.adjacent,b=last.all.adjacent
  assert.equal(a.all.pairs,2*w*h-w-h)
  assert.equal(a.all.merged,repeat)
  assert.equal(a.all.mergedByOne,repeat)
  assert.equal(a.bright.merged,repeat)
  assert.equal(b.bright.merged,0)
  assert.equal(b.bright.separated,repeat)
  assert.equal(b.all.merged,repeat)
  assert.equal(b.all.mergedByOne,0)
  assert.equal(b.all.strongestMerge.maxChannelDifference,12)
  assert.equal(last.all.fromInput.eligible,2*repeat-h)
  assert.equal(last.all.fromInput.fixedCoreDarkerNeighbor,repeat)
  assert.equal(last.all.fromInput.meanGapBefore,11)
  assert.equal(last.all.fromInput.meanGapAfter,36)
  assert.deepEqual(last.all.fromBase,last.all.fromInput)
  assert.equal(last.target.fromInput.affected,h)
  assert.equal(last.reference.adjacent.all.merged,h)
  assert.equal(last.protect.adjacent.all.merged+last.protect.adjacent.all.separated,0)
  assert.equal(last.protect.adjacent.all.meanStepBefore,last.protect.adjacent.all.meanStepAfter)
})
