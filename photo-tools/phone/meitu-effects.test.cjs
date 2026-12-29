'use strict'
const test=require('node:test')
const assert=require('node:assert/strict')
const {keys,normalize,format,parse}=require('./meitu.cjs')
const {inspectEffects,effectLines}=require('./meitu-effects.cjs')
const {prepare,review,reply}=require('./meitu-direct.cjs')

test('every supported sign has a named effect and a rollback cue, never a recipe',()=>{
  assert.equal(keys.length,43)
  assert.deepEqual(inspectEffects({}),{items:[],interactions:[]})
  assert.deepEqual(effectLines({}),[])
  let count=0
  const oneWay=[]
  for(const name of keys)for(const value of [-1,1]){
    const candidate=Object.freeze({[name]:value})
    try{normalize(candidate)}catch(err){
      assert(err instanceof RangeError)
      assert.equal(value,-1)
      oneWay.push(name)
      assert.throws(()=>inspectEffects(candidate),RangeError)
      continue
    }
    const doc=inspectEffects(candidate)
    count++
    assert.equal(doc.items.length,1)
    assert.equal(doc.items[0].name,name)
    assert.equal(doc.interactions.length,0)
    for(const text of [doc.items[0].watch,doc.items[0].guard]){
      assert(text.length>=7&&!/[0-9\n]/.test(text))
    }
    assert.deepEqual(inspectEffects({[name]:value*30}),doc)
    if(value<0)assert.notEqual(inspectEffects({[name]:1}).items[0].watch,doc.items[0].watch)
  }
  assert.deepEqual(oneWay,['智能补光','褪色','锐化','颗粒','色散','自然光','弱光','逆光','色调分离-高光-黄色','色调分离-阴影-蓝色'])
  assert.equal(count,76)
  for(const v of [{氛围:NaN},{'HSL-色相-粉色':4},{曲线:1},{色散:-1}])assert.throws(()=>inspectEffects(v))
})

test('checks distinguish opposite changes, model limits and possible collateral changes',()=>{
  assert.match(effectLines({暗角:1}).join(''),/外围压暗/)
  assert.match(effectLines({暗角:-1}).join(''),/外围泛白/)
  assert.match(effectLines({色调:-1}).join(''),/绿端/)
  assert.match(effectLines({色调:1}).join(''),/红紫端/)
  assert.match(effectLines({饱和度:-2}).join(''),/最低仍可能留色/)
  assert.match(effectLines({饱和度:2}).join(''),/读数可能相反/)
  assert.match(effectLines({光感:1}).join(''),/暖色/)
  assert.match(effectLines({光感:-1}).join(''),/负向响应待核/)
  for(const k of ['色散','氛围','自然光','弱光','逆光','褪色','清晰度']){
    const row=inspectEffects({[k]:k==='清晰度'?-1:1}).items[0]
    assert.match(row.watch+row.guard,/未分离|待核|未核/)
  }
  const red=inspectEffects({'HSL-色相-红色':2}).items[0]
  red.refs.push('local')
  assert.deepEqual(inspectEffects({'HSL-色相-红色':2}).items[0].refs,['red'])
})

test('surface overlapping risks without altering a single value or adding a chat paragraph',()=>{
  const samples=[
    [{亮度:1,曝光:-1,光感:1},'中间调近似等亮'],
    [{暗部:1,高光:-1},'看亮暗之间'],
    [{暗部:12,高光:-20},'黑处浮起先退暗部'],
    [{亮度:4,智能补光:11},'鼻梁和脸颊'],
    [{色温:7,饱和度:6},'灰白物偏色'],
    [{清晰度:-12,颗粒:14},'平色还起砂'],
    [{'HSL-明度-红色':-6,'HSL-饱和度-红色':-9},'暗纹并黑'],
    [{色散:1,锐化:1,颗粒:2},'平色'],
    [{自然光:1,弱光:1,逆光:1},'场景名称'],
    [{暗部:1,智能补光:1},'单关辅助光'],
    [{色温:1,'色调分离-高光-黄色':1},'重复染色'],
    [{褪色:3,饱和度:-3},'取下褪色'],
    [{氛围:-1,对比度:1},'单关氛围'],
    [{色调:-1,'HSL-饱和度-橙色':-1},'重新辨认'],
    [{饱和度:-1,'HSL-明度-红色':1},'互相抵消'],
    [{饱和度:-1,曝光:1},'中性物和肤色'],
    [{'HSL-饱和度-红色':1,光感:-1},'单关整体']
  ]
  for(const [values,cue] of samples){
    const plan={观察:'有光的部位仍保留转折',取舍:'留住人物肩上的浅色布纹',验收:'脚边的路应该仍有亮暗分界',
      调整:Object.entries(values).map(([k,v])=>[k,v,'试查作用范围'])}
    if(Object.keys(values).some(n=>n.startsWith('HSL-')))plan.同色='衣服和前景互相影响'
    const doc=prepare(plan),answer=reply(doc),report=review(doc)
    assert.equal(doc.block,format(values))
    assert.deepEqual(parse(doc.block),normalize(values))
    assert(report.includes(cue))
    assert(!answer.includes(cue)&&!answer.includes('合用检查'))
    assert.equal(reply(doc),answer)
  }
})

test('editor checks the complete revised state, including retained choices and ignoring withdrawals',()=>{
  const old=format({光感:2,高光:-1,锐化:1})
  const doc=prepare({观察:'浅色部分偏亮',取舍:'保留眼镜框的细边',验收:'背景灯仍然明亮',
    调整:[['光感',0,'撤回整体提亮'],['清晰度',2,'衣料纹路']],反馈:'墙亮了'},old)
  const checks=inspectEffects(doc.values)
  assert.deepEqual(checks.items.map(t=>t.name),['高光','锐化','清晰度'])
  assert.match(review(doc),/锐化、清晰度/)
  assert.doesNotMatch(review(doc),/暖色是否同时更浓/)
  assert.doesNotMatch(reply(doc),/逐项复核|清晰度　|单关/)
})
