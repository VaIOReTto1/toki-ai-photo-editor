'use strict'
const assert=require('node:assert/strict')
const test=require('node:test')
const {combined}=require('./meitu-cases.cjs')
const {original,lookup,report}=require('./meitu-original.cjs')
const {prepare,reply}=require('../../phone/meitu-direct.cjs')
const {parse,format}=require('../../phone/meitu.cjs')
const all=combined(),byId=id=>all.find(r=>r.id===id)
const tally=(items,key)=>Object.fromEntries(Object.entries(Object.groupBy(items,r=>r[key])).map(([k,v])=>[k,v.length]))

test('separate 900 original comparisons, including unchanged sources, from the 600 trials against other edits',()=>{
  const records=all.map(original).filter(Boolean)
  assert.equal(new Set(records.map(x=>x.id)).size,900)
  assert.deepEqual(tally(records,'wave'),{'新题':300,'留出':300,'显影':300})
  assert.deepEqual(tally(records,'result'),{'胜':539,'负':33,'分歧':235,'平':33,'弃':9,'未变':51})
  for(const z of records){
    assert.doesNotMatch(z.query,/[-+]\d|色调分离-|HSL-|^\x60{3}/imu)
    assert.equal(z.notes.length,z.result==='未变'?0:2)
  }
  assert.deepEqual(all.filter(r=>r.result==='胜'&&original(r)?.result==='负').map(r=>r.id),['M622','M807','M821'])
  assert.equal(original(byId('L042')).result,'负')
  assert.equal(original(byId('L008')).result,'胜')
  assert.equal(original(byId('L050')).result,'未变')
  assert.equal(original(byId('M102')),null)
  assert.equal(original(byId('X010')),null)
})
test('use the two exact votes, not an adjacent trial, and reject inconsistent vote or summary',()=>{
  const row=byId('M622'),second=byId('L042')
  for(const n of original(row).notes)assert.equal(n.choice,'原片')
  assert.match(original(row).notes[1].why,/翘脚/)
  assert.throws(()=>original({...row,summary:row.summary.replace('复选结果与原片，后者胜','复选结果与原片，前者胜')}))
  assert.throws(()=>original({...row,text:row.text.replace('验收 k00066','初选 k00066')}))
  assert.throws(()=>original({...second,text:second.text.replace('新稿对原片 · 负','新稿对原片 · 胜')}))
  assert.throws(()=>original({...second,text:second.text.replace('新稿对原片 · 负\n\n第1轮选后者','新稿对原片 · 负\n\n第1轮选前者')}))
})
test('restrict to what can be seen, respect IDs, and never invent a contrary vote',()=>{
  const q=lookup(all,['Ｍ６２２','m102','L008','m622'])
  assert.deepEqual(q.top.map(t=>t.id),['M622','L008'])
  assert.deepEqual(q.unavailable,['m102'])
  const hits=lookup(all,['逆光'])
  assert.deepEqual(hits.top.slice(0,2).map(r=>r.result),['胜','负'])
  assert.equal(lookup(all,['人像','逆光']).hits.every(r=>r.query.includes('人像')&&r.query.includes('逆光')),true)
  assert.match(report(all,['L042','暗树干']),/没有同时找到/)
  assert.match(report(all,['L042','动物']),/没有匹配/)
  assert.match(report(all,['M102']),/没有直接对原片/)
  assert.doesNotMatch(report(all,['M622','L008','M601']),/HSL-|\x60{3}|[+-][0-9]|调整胜.*M622/)
  assert.throws(()=>report(all,['--full']))
  assert.throws(()=>report(all,[]))
})

test('all 1,500 historical choices round-trip, including a one-field change and explicit retention',()=>{
  let retained=0,edits=0
  for(const row of all){
    // Format regression only. Never attribute these test placeholders to an editor or a user.
    const meta={观察:row.intent,取舍:'测试原段复写',验收:'核对逐项相等'}
    if(!row.paragraph){
      assert.equal(prepare({...meta,保留原片:true,调整:[]}).block,null)
      retained++
      continue
    }
    const initial=parse(row.paragraph)
    const steps=Object.entries(initial).filter(([,v])=>v).map(([k,v])=>[k,v,'复写原值'])
    const other=row.paragraph.includes('HSL-')?{同色:'仅测试文字兼容'}:{}
    const draft=prepare({...meta,...other,调整:steps})
    assert.equal(draft.block,row.paragraph,row.id)
    assert.equal(reply(draft).split('\x60\x60\x60').length,3)
    const value=initial.曝光===1?-1:1
    const revision=prepare({...meta,...other,反馈:'仅测试替换',调整:[['曝光',value,'替换测试']]},draft.block)
    assert.equal(revision.block,format({...initial,曝光:value}),row.id)
    assert.equal(revision.changed.length,1)
    edits++
  }
  assert.equal(edits,1422)
  assert.equal(retained,78)
})
