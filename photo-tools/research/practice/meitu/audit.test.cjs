'use strict'
const test=require('node:test'),assert=require('node:assert/strict')
const {consensus,outcome,contrasts}=require('./policy.cjs')
const {table,name}=require('./stock.cjs')
const {fromCode,format}=require('../../../phone/meitu.cjs')
const {isolate,observe,impact}=require('./evidence.cjs')
const {preview}=require('../../../phone/meitu-preview.cjs')
const {hash}=require('../blind/replay.cjs')
const rgb=r=>Buffer.from(r.flatMap(t=>[t,t,t]))
test('three cohorts and original links are distinct, without looking at any file',()=>{
 const rows=table()
 for(const wave of ['new','paired','reserve']){
  const group=rows.filter(q=>q.wave===wave)
  for(const kind of ['portrait','scene','mobile']){
   assert.equal(group.filter(q=>q.group===kind).length,100)
  }
 }
 for(const k of ['grid','pixels','id','sid'])assert.equal(new Set(rows.map(q=>q[k])).size,900)
 assert.equal(new Set(rows.filter(q=>q.group==='portrait').map(q=>q.sid.split('_')[0])).size,300)
 assert.equal(new Set(rows.filter(q=>q.previous!=='-').map(q=>q.previous)).size,300)
 for(const r of rows){
  assert(!name(r).includes('..')&&name(r)!==name(r,true))
  if(r.wave!=='paired')assert(+r.similarity<=.981)
 }
})
test('a disagreement or tie cannot override the initial pick',()=>{
 for(const s of 'OMN')for(const a of 'OMNT')for(const b of 'OMNT'){
  assert.equal(consensus(s,a,b),a===b&&a!=='T'?a:s)
  assert.equal(consensus(s,a,b,true),s)
 }
 assert.throws(()=>consensus('O','M',''))
 assert.throws(()=>consensus('T','M','N'))
 assert.deepEqual(Object.values(contrasts('new')),['QO','QM','QS'])
 assert.deepEqual(Object.values(contrasts('paired')),['SP','QP','QM','QS'])
 assert.throws(()=>contrasts('reserve'))
})
test('presented and native duplicates cannot attract votes',()=>{
 for(const [a,b] of [[true,false],[false,true]]){
  assert.throws(()=>outcome(a,b,['W','W']))
  assert.equal(outcome(a,b,[]),a?'same':'display')
 }
 for(const a of 'WLTR') for(const b of 'WLTR')assert.equal(outcome(false,false,[a,b]),a===b?a:'split')
 assert.throws(()=>outcome(false,false,['T']))
 assert.throws(()=>outcome(false,false,['W','Z']))
})
test('encoded delta, stepwise addition and removing a setting need separate evidence',()=>{
 const bytes=rgb([0,35,122,146,255,220,180,43,99,32,146,251])
 const raw={width:4,height:3,channels:3}
 const q={id:'demo',group:'scene',wave:'new',pixels:hash(bytes)}
 const draft={id:q.id,boxes:[[0,0,51,40],[30,30,100,68],[0,60,70,100]],width:4,height:3,options:{}}
 for(const [k,code] of [['M','暗+28 高-17 曝+5 温+11 蓝饱-17 冷+3'],['N','亮-6 对+9 弱+7 角+8']]){
  draft.options[k]={code,pixels:hash(preview(bytes,raw,fromCode(code)))}
 }
 const src={bytes,raw}
 const a=observe(q,src,draft)
 const trace=isolate(src,draft,'M',true)
 assert.equal(a.M.text,hash(Buffer.from(format(fromCode(draft.options.M.code)))))
 assert.equal(a.M.base.pixels,trace.pixels)
 assert.deepEqual(trace.logs.at(-1).areas,a.M.base.areas)
 assert.equal(trace.logs.length,6)
 assert.equal(trace.logs[0].prior,hash(bytes))
 assert.equal(trace.logs.at(-1).prior,trace.logs.at(-1).without)
 assert(trace.logs.some(z=>z.marginal.shift!==z.addition.shift))
 assert.equal(impact(bytes,bytes).change,0)
 assert.equal(impact(rgb([12,18]),rgb([32,38])).shift,20)
 assert.equal(impact(rgb([0,38]),rgb([1,255])).newFull,1)
 assert.throws(()=>isolate(src,draft,'P'))
 draft.options.N.pixels=hash(bytes)
 assert.throws(()=>observe(q,src,draft))
})
