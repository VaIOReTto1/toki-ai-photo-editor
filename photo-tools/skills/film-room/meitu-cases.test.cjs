'use strict'
const test=require('node:test')
const assert=require('node:assert/strict')
const {format}=require('../../phone/meitu.cjs')
const {chapter,select,all}=require('./meitu-cases.cjs')
const block=format({高光:-21,'HSL-明度-蓝色':12})
const example=(id,result='前者胜',leave=false)=>[
 '## '+id,'','**留出 · 多场景 · 室内**　初选另一稿，复选保留'+(leave?'原片':'第一稿')+'。','',
 '亮窗旁有一只杯子。','','复选结果与对照复选，'+result+'。复选结果与原片，后者胜。','',
 '<details>','看杯柄。','</details>','',
 ...(leave?[]:['<details>','```text',block,'```','</details>']),''].join('\n')
test('the designated contest drives the label, not a different comparison or the presence of edits',()=>{
 const src=example('M701','前者胜',true)+example('M702','后者胜')+example('M703','两票分歧')+example('M704','前者胜')
 const cards=chapter(src)
 assert.deepEqual(cards.map(v=>v.result),['胜','负','分歧','胜'])
 assert.equal(cards[0].paragraph,null)
 assert.equal(cards[1].paragraph,block)
 assert.deepEqual(select(cards,['Ｍ７０２','m701']).map(z=>z.id),['M702','M701'])
 assert.deepEqual(select(cards,['亮窗','杯柄']).map(z=>z.result),['胜','负','分歧','胜'])
 assert.equal(select(cards,['夜雨']).length,0)
 assert.throws(()=>chapter(src.replace('高光 -21','高光 -21\n高光 -21')))
 assert.throws(()=>chapter(src.replace('对照复选','没有此对照')))
})
test('the full Meitu book has one exact entry per unique ID, with no title or review text in the import field',()=>{
 const cards=all()
 assert.equal(cards.length,1200)
 for(const q of cards){
   assert.equal(q.keep==='原片',!q.paragraph)
   assert.equal(select(cards,[q.id])[0],q)
 }
 const allHits=select(cards,['初选'])
 assert.equal(new Set(allHits.map(q=>q.id)).size,1200)
 assert.equal(cards[11].paragraph,null)
 assert(cards[168].text.includes('**勘误**'))
 assert.deepEqual(select(cards,['Ｘ００３','M001']).map(r=>r.id),['X003','M001'])
 assert.equal(cards[1199].label,'复选结果与上轮初选')
 assert.equal(cards[1199].wave,'补测')
})
