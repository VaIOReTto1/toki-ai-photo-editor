'use strict'
const test=require('node:test'),assert=require('node:assert/strict')
const {evaluate,compare,stats}=require('./colour-check.cjs')
const e=(...delta)=>({delta,peak:Math.max(...delta.map(Math.abs))})
const mk=(...x)=>x.map(v=>e(...v))
const red=mk([-3,1,0],[1,0,0])
const orange=mk([3,-1,0],[0,2,0])
const yellow=mk([0,0,0],[0,-6,0])
test('overlap requires one common swatch, opposition requires one common channel and threshold',()=>{
 assert.equal(compare(red,orange,3),2)
 assert.equal(compare(red,yellow,3),0)
 assert.equal(compare(red,yellow,1),1)
 assert.equal(compare(orange,yellow,1),2)
 assert.equal(compare(orange,yellow,3),0)
 assert.equal(compare(red,orange,4),0)
})
test('different axes of one colour do not count as cross-colour overlap or double a recipe',()=>{
 const raw={'HSL-明度-红色':red,'HSL-色相-红色':yellow,'HSL-饱和度-橙色':orange}
 const soft=evaluate(raw,1),firm=evaluate(raw,3)
 assert.deepEqual([...soft],[['红、橙',2]])
 assert.deepEqual(stats([{used:3,soft,firm},{used:0,soft:new Map(),firm:new Map()}]),[2,1,1,1,1,1,1])
 assert.throws(()=>evaluate({...raw,'HSL-明度-洋红色':orange},1))
})
