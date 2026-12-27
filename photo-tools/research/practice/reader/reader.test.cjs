// An offline, browser-independent smoke test of the actual search and filter handlers.
const test=require('node:test'),assert=require('node:assert/strict')
const fs=require('node:fs'),path=require('node:path'),vm=require('node:vm')
const source=fs.readFileSync(path.join(__dirname,'reader.js'),'utf8')
function page(initial='',records){
  const elements={}
  function node(tagName){
    return {children:[],tagName,value:'',textContent:'',dataset:{},
      replaceChildren(...ns){this.children=ns;this.value=''},
      append(...ns){this.children.push(...ns)},
      setAttribute(k,v){this[k]=v},focus(){},scrollIntoView(){}}
  }
  const document={
    createElement:node,
    getElementById:k=>(elements[k]??=node(k)),
    createTextNode:textContent=>({textContent})}
  const container=document.getElementById('records')
  container.textContent=JSON.stringify(records)
  vm.runInNewContext(source,{document,location:{hash:initial}})
  const names=()=>elements.results.children.filter(n=>n.tagName==='article').map(n=>n.children[0].children[0].textContent)
  const enter=q=>{elements.q.value=q;elements.q.oninput();return names()}
  return {elements,names,enter}
}
const sample=Array.from({length:11},(_,i)=>({
  id:'G'+String(i+1).padStart(3,'0'),kind:'global',key:'G'+String(i+1).padStart(3,'0')+' · '+(i===1?'test/img_0042':i+'_0'),
  outcome:i?'同一底稿':'回看改选',lesson:'成片复查',title:i?'雨中 · 眼镜':'蓝窗',summary:'复核',tags:i?['雨']:['蓝'],
  topic:'街景',sections:[['投票',[['判断','确认']]]]}))
test('multi-image links, full-width IDs and order, aliases and combined word search',()=>{
  const app=page('#G008%20G001',sample)
  assert.deepEqual(app.names(),[sample[7].key,sample[0].key])
  assert.deepEqual(app.enter('Ｇ００２ G002 眼镜'),[sample[1].key])
  assert.deepEqual(app.enter('G001 G011 雨中'),[sample[10].key])
  assert.deepEqual(app.enter('2_0 img_0042'),[sample[2].key,sample[1].key])
  assert.deepEqual(app.enter('test/img_0042'),[sample[1].key])
  assert.deepEqual(app.enter('3_1'),[])
  assert.deepEqual(app.enter('G999'),[])
  assert.equal(app.elements.next.disabled,true)
  assert.equal(page('#invalid%rr',sample).names().length,8)
})
test('pagination and filters reset the page, match exact tags and render section content as text',()=>{
  const {elements:e,names}=page('#global',sample)
  assert.equal(e.tabs.children.find(z=>z.dataset.id==='global')['aria-pressed'],'true')
  assert.equal(names().length,8)
  e.next.onclick();assert.equal(names().length,3)
  assert.equal(e.next.disabled,true)
  e.tag.value='蓝';e.tag.onchange()
  assert.deepEqual(names(),[sample[0].key])
  assert.equal(e.results.children[0].children.at(-1).tagName,'details')
  e.reset.onclick()
  assert.equal(names().length,8)
  assert.ok(e.prev.disabled)
  assert.ok(!e.next.disabled)
})
