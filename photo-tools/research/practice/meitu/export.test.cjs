'use strict'
const test=require('node:test')
const assert=require('node:assert/strict')
const {spawnSync}=require('node:child_process')
const {format,parse,fromCode,keys}=require('../../../phone/meitu.cjs')
const {lines}=require('./stock.cjs')
const {bundle}=require('./export.cjs')
test('two known choices export just that complete round-trippable paragraph',()=>{
  const records=lines('authors/01')
  for(const [id,mode]of [['M001','M'],['M004','N']]){
    const r=records.find(z=>z.id===id)
    assert.equal(r.S,mode)
    const d=bundle(id,'S'),v=fromCode(r.options[mode].code)
    assert.deepEqual(d,{id,sel:mode,text:format(v)})
    assert.deepEqual(parse(d.text),v)
    const rows=d.text.split('\n')
    assert.deepEqual(rows.slice(0,20).map(s=>s.split(' ')[0]),keys.slice(0,20))
    assert(rows.slice(20).every(s=>!s.endsWith(' 0')))
    assert(!/[：:|]|滤镜|粉色|洋红|裁剪|曲线/.test(d.text))
  }
})
test('original pick returns no parameter text or partially reusable block',()=>{
  assert.deepEqual(bundle('M012','S'),{id:'M012',sel:'O',text:null})
  const o=spawnSync(process.execPath,[require.resolve('./export.cjs'),'M012','S'],{encoding:'utf8'})
  assert.equal(o.status,2)
  assert.equal(o.stdout,'')
  assert.match(o.stderr,/保留原片/)
})
test('unknown IDs, roles and labels fail with no export',()=>{
  for(const id of ['M00','M001/M004','','M1','G001','M901','M001 '])assert.throws(()=>bundle(id,'M'))
  assert.throws(()=>bundle('M001','P'))
  const o=spawnSync(process.execPath,[require.resolve('./export.cjs'),'M001','M','M004'],{encoding:'utf8'})
  assert.equal(o.status,1);assert.equal(o.stdout,'')
})
