'use strict'
const test=require('node:test')
const assert=require('node:assert/strict')
const {normalize,format,keys}=require('./meitu.cjs')
const {inspectEvidence,intensityPlan,pairPlan,strengthGrid,reviewEvidence}=require('./meitu-evidence.cjs')
const {inspectEffects}=require('./meitu-effects.cjs')
const {prepare,review,reply}=require('./meitu-direct.cjs')
const {catalogue,build}=require('../research/practice/meitu/response/catalog.cjs')

test('the editor looks up real observations by sign, never mirrors the opposite sign',()=>{
  const index=build(catalogue().rows)
  assert.deepEqual(index,require('./meitu-evidence.json'))
  assert.equal(Object.keys(index).length,76)
  assert.deepEqual(inspectEvidence({}),[])
  assert.deepEqual(reviewEvidence({}),[])
  const check=(name,value)=>inspectEvidence({[name]:value})[0]
  assert.equal(check('清晰度',-7).tier,'相邻有条件')
  assert.deepEqual(check('清晰度',-7).refs,['TP-dressClarity'])
  assert.equal(check('逆光',7).tier,'相邻有条件')
  assert.deepEqual(check('逆光',7).refs,['TP-shopBack','TP-hotelBack'])
  assert(check('清晰度',7).refs.includes('V-sunset-7'))
  assert.equal(check('光感',-1).tier,'相邻有条件')
  assert.deepEqual(check('光感',-1).refs,['K-Fde'])
  assert.equal(check('曝光',-1).tier,'待核')
  assert(check('光感',1).refs.includes('S-daisies'))
  assert.equal(check('曝光',1).tier,'待核')
  assert.equal(check('HSL-色相-红色',1).tier,'仅混合')
  assert(check('HSL-色相-红色',1).refs.includes('TP-paperRed'))
  assert.equal(check('HSL-饱和度-绿色',-1).tier,'仅拖动')
  for(const [v,id] of [[1,'LS-rosePlus'],[-1,'LS-roseMinus']]){
    const red=check('HSL-明度-红色',v)
    assert.equal(red.tier,'同项截图或停留')
    assert(red.refs.includes(id))
    assert(!red.refs.includes(v>0?'LS-roseMinus':'LS-rosePlus'))
  }
  assert(check('HSL-明度-黄色',1).refs.includes('V-blossom-6'))
  const record=check('色温',3)
  record.refs.push('changed')
  assert(!check('色温',3).refs.includes('changed'))
  for(const k of ['色散','光感','曝光','自然光','弱光','逆光'])
    assert(!check(k,1).refs.some(x=>x.includes('flash')))
})

test('strength checks preserve every other field and never suggest a stronger value',()=>{
  for(const k of keys)for(const v of [-100,-17,-1,1,2,25,100]){
    const input=Object.freeze({[k]:v,[k==='色温'?'色调':'色温']:-12})
    let full
    try{full=normalize(input)}catch(e){assert(e instanceof RangeError);assert.throws(()=>intensityPlan(input,k));continue}
    const list=intensityPlan(input,k)
    assert.equal(list.length,Math.abs(v)===1?2:3)
    assert.equal(list[0][k],0)
    assert.deepEqual(list.at(-1),full)
    for(let i=0;i<list.length;i++){
      assert.deepEqual({...list[i],[k]:v},full)
      if(i)assert(Math.sign(list[i][k])===Math.sign(v)&&Math.abs(list[i][k])>Math.abs(list[i-1][k]))
    }
  }
  assert.throws(()=>intensityPlan({亮度:4},'饱和度'))
  assert.throws(()=>intensityPlan({色温:1},'toString'))
})

test('joint review fixes the base state in all four comparisons, with no aliases',()=>{
  const s=Object.freeze({亮度:-7,高光:-3,颗粒:6,'HSL-色相-黄色':-2})
  const x=pairPlan(s,'高光','亮度')
  assert.deepEqual(x.neither,normalize({...s,亮度:0,高光:0}))
  assert.deepEqual(x.onlyA,normalize({...s,亮度:0}))
  assert.deepEqual(x.onlyB,normalize({...s,高光:0}))
  x.onlyA.亮度=40
  assert.deepEqual(x.both,normalize(s))
  assert.throws(()=>pairPlan(s,'高光','高光'))
  assert.throws(()=>pairPlan(s,'亮度','色调'))
  assert.throws(()=>pairPlan(s,'亮度','constructor'))
})

test('conditional warnings reach the reviewer only and the chat remains a single block',()=>{
  const cases=[
    [{亮度:3,高光:2},'浅处泛白'],
    [{亮度:3,高光:-2},'浅衣与暖衣'],
    [{对比度:3,高光:2},'颜色仍可能更浓'],
    [{色温:3,色调:2},'皮肤和冷色衣料'],
    [{锐化:3,清晰度:2},'细纹更重'],
    [{光感:-7,氛围:9},'分开看头发和脸颊'],
    [{'HSL-饱和度-绿色':2,'HSL-饱和度-蓝色':1},'蓝天倒影'],
    [{亮度:4,暗部:5},'已提亮的天空'],
    [{亮度:4,清晰度:2},'大块明暗'],
    [{色调:-4,色温:-3},'校色后'],
    [{'HSL-色相-黄色':-3,'HSL-饱和度-黄色':-2},'明暗回到原处'],
    [{'HSL-明度-黄色':3,'HSL-明度-橙色':2},'横跨两个色区'],
    [{'色调分离-阴影-蓝色':2,'HSL-明度-蓝色':-1},'阴影着色']
  ]
  for(const [q,needle] of cases){
    const doc=prepare({观察:'蓝色反光盖过了原有的明暗',取舍:'保住暗处的形状',验收:'窗边亮度和质感都还在',
      ...(Object.keys(q).some(k=>k.startsWith('HSL-'))?{同色:'领口和天光附近的蓝色'}:{}),调整:Object.entries(q).map(([k,v])=>[k,v,'核对同色表面'])})
    const msg=reply(doc),memo=review(doc)
    assert(inspectEffects(q).interactions.some(x=>x.reason.includes(needle)))
    assert(memo.includes(needle)&&memo.includes('只开甲')&&memo.includes('方向与力度复核'))
    assert.equal(doc.block,format(q))
    assert(!msg.includes(needle)&&!msg.includes('直接比较')&&!msg.includes('只开甲')&&!msg.includes('录屏停留'))
    assert.equal(msg.split(doc.block).length,2)
  }
})

test('crossed strength checks include single-arm states and neither, without repeated rows or model outputs',()=>{
  for(const [a,b,n] of [[-7,8,9],[-1,8,6],[-1,1,4],[-40,25,9]]){
    const q=Object.freeze({对比度:a,高光:b,颗粒:9})
    const grid=strengthGrid(q,'对比度','高光')
    assert.equal(grid.length,n)
    assert.equal(new Set(grid.map(s=>JSON.stringify(s))).size,n)
    assert.deepEqual(grid.at(-1),normalize(q))
    for(const row of grid){
      assert.deepEqual({...row,对比度:a,高光:b},normalize(q))
      assert([0,Math.sign(a)*Math.round(Math.abs(a)/2),a].includes(row.对比度))
      assert([0,Math.sign(b)*Math.round(Math.abs(b)/2),b].includes(row.高光))
    }
    for(const corner of Object.values(pairPlan(q,'对比度','高光')))assert(grid.some(s=>JSON.stringify(s)===JSON.stringify(corner)))
  }
  assert.throws(()=>strengthGrid({曝光:1},'曝光','曝光'))
  assert.throws(()=>strengthGrid({曝光:1,亮度:0},'曝光','亮度'))
})
test('a mixed case is never upgraded in the review and omitted directions remain unknown',()=>{
  const q={'HSL-饱和度-红色':-4,'HSL-色相-青色':9,弱光:7}
  const cues=inspectEvidence(q)
  assert.deepEqual(cues.find(x=>x.name==='HSL-饱和度-红色').refs,['J-garden'])
  assert.equal(cues.find(x=>x.name==='HSL-饱和度-红色').tier,'仅混合')
  assert.equal(cues.filter(x=>x.tier==='待核').length,2)
  assert.match(reviewEvidence(q).join(' '),/仅混合（J-garden）/)
  assert.match(reviewEvidence(q).join(' '),/回同一档/)
  assert.match(inspectEffects(q).items.find(x=>x.name==='弱光').watch,/暗光修复/)
})
