'use strict'
const test=require('node:test')
const assert=require('node:assert/strict')
const {format}=require('../../phone/meitu.cjs')
const {chapter,select,all,attachReview}=require('./meitu-cases.cjs')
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
 assert.equal(cards.filter(z=>z.post).length,300)
 assert.equal(cards.filter(z=>z.post?.includes('模拟核对后')).length,31)
 assert.equal(cards.filter(z=>z.post?.includes('复选留原片')).length,14)
 for(const z of cards){
   assert.equal(!!z.post,z.id.startsWith('X'))
   assert.equal((z.text.match(/\x60\x60\x60text/g)||[]).length,z.paragraph?1:0)
   assert(!z.paragraph||!/初看|核对后/.test(z.paragraph))
 }
 assert.equal(select(cards,['X148','镜框下的转折'])[0].id,'X148')
 assert.match(select(cards,['x050'])[0].post,/一个像素/)
})
test('post-outcome details cannot add an import, move cards or claim an unused control',()=>{
 const r={id:'X003',wave:'补测',text:'text',query:'a',paragraph:block}
 const n={id:r.id,step:'查',field:'高光',value:-21,note:'在窗外的花和室内这盏灯之间来回看，留意高光有没有把白纱的纹理带走。'}
 assert.deepEqual(attachReview([r],[n],{})[0].paragraph,r.paragraph)
 for(const change of [{step:'原'},{value:21},{value:0},{id:'X004'},{field:'锐化'},{note:'a\n曝光 -5'}]){
    assert.throws(()=>attachReview([r],[{...n,...change}],{}))
 }
 assert.throws(()=>attachReview([r],[n],{X003:'<tag>。'}))
 assert.throws(()=>attachReview([r],[n],{X004:'质疑。'}))
})
