'use strict'
const test=require('node:test')
const assert=require('node:assert/strict')
const {preview,makeTone,profiles,stages}=require('./meitu-preview.cjs')
const {keys,parse,normalize,fromCode,format}=require('./meitu.cjs')
const ramp=Buffer.from(Array.from({length:768},(_,i)=>Math.floor(i/3)))
const raw={width:256,height:1,channels:3}
const points=(b,v)=>[...b.subarray(v*3,v*3+3)]
function run(code,profile,b=ramp,r=raw){
  return preview(b,r,parse(format(fromCode(code))),profile)
}
test('raw source is immutable, zero is exact including non-neutral colours',()=>{
  const b=Buffer.from(Array.from({length:768},(_,i)=>i*71%251)),copy=Buffer.from(b)
  assert.deepEqual(run('0','base',b),b)
  assert.deepEqual(run('对+1','base',b),run('对+1','base',b))
  assert.deepEqual(copy,b)
  assert.throws(()=>run('0','apple',b))
  assert.throws(()=>run('0','base',b.subarray(0,13)))
  assert.throws(()=>run('粒+7'));assert.throws(()=>run('散+3'))
  assert.deepEqual([...Object.values(stages).flat(),'颗粒','色散'].sort(),[...keys].sort())
})
test('model light curves are monotone with explicit sensitivity bracket',()=>{
  for(const m of Object.values(profiles)){
    for(const code of ['对+18 暗+30 高-21','暗+90 高-100 对-86 褪+65','亮-3 光+8 暗+15','逆+60 自+14 曝+23 暗+67']){
      const t=makeTone(fromCode(code),m)
      assert(t.every((v,i)=>v>=0&&v<=1&&(!i||v>=t[i-1])))
    }
  }
  const code='暗+20 逆+10 光+10'
  const [a,b,c]=['mild','base','strong'].map(k=>run(code,k)[3*49])
  assert(a>49&&b>a&&c>b)
  assert.deepEqual(points(run('暗+20'),200),[200,200,200])
  assert.deepEqual(points(run('高-24'),44),[44,44,44])
  assert(run('高-24')[3*200]<200)
})
test('HSL affects the intended colour and protects neutrals, including red wrap',()=>{
  const b=Buffer.from([215,51,52, 215,52,51, 40,61,178, 13,151,24, 140,139,140])
  const z=run('红饱-30','base',b,{...raw,width:5})
  assert(z[0]<215&&z[3]<215)
  assert.deepEqual(z.subarray(6),b.subarray(6))
  assert.deepEqual(run('紫饱+48 红相+60 蓝明-50'),ramp)
  assert(run('红相+45','base',b,{...raw,width:5})[1]>51)
  const u=run('蓝明+25','base',b,{...raw,width:5})
  assert(u[7]>b[7])
})
test('a hue-neutral input stays neutral at all luminances and split tones target opposite ends',()=>{
  const b=run('高-20 暗+30 光+10')
  for(let i=0;i<256;i++)assert.equal(new Set(points(b,i)).size,1)
  const t=run('暖+20 冷+18')
  assert(t[210*3]>t[210*3+2]&&t[40*3]<t[40*3+2])
  const warm=run('温+15')
  assert(warm[381]>warm[383])
})
test('data-driven coverage of all 41 previewed controls on synthetic pixels',()=>{
  const rgb=Buffer.from(Array.from({length:48*48*3},(_,i)=>(i%3===0?(i%48)*5:i%3===1?Math.floor(i/48)%48*5:(i*29+31)%255)))
  for(const k of Object.values(stages).flat()){
    const y=preview(rgb,{...raw,width:48,height:48},normalize({[k]:27}))
    assert(!y.equals(rgb),k)
  }
})

test('the independent grey patch examples in the author addendum replay exactly',()=>{
  for(const [code,low,high] of [['对+10',45,211],['暗+10',55,208],['高-10',48,202]]){
    const z=run(code,'base')
    assert.deepEqual(points(z,48),[low,low,low])
    assert.deepEqual(points(z,208),[high,high,high])
  }
})
