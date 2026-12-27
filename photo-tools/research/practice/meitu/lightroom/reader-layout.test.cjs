'use strict'
// Block all HTTP(S), no user sessions. Search and layout checks use a private Chromium context.
const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict')
const test=require('node:test')
const {pack,charts}=require('./reader-pack.cjs')
const {prepare,filter}=require('./reader.js')
const {parse}=require('../../../../phone/meitu.cjs')
const fixture=process.env.TOKI_LR_FIXTURES==='1'
function sample(){
  const arm={intent:'背光下的两片衣摆如何分开',pick:'N',drafts:[['一','曝光 +1'],['二','对比度 +2']],
       used:['对比度 +2'],decision:'展示测试',review:['检查画面','<img src=x>']}
  const rows=Array.from({length:12},(_,i)=>({
    id:'L'+String(i+1).padStart(3,'0'),group:i===3?'scene':'portrait',category:'仅供界面测试',main:'W',original:'W',prior:'L',
    new:arm,old:arm,learning:{group:'light',title:'对比度 +2',clarity:'有限',body:['四周暗了一点']},review:'',zone:'',paste:'对比度 +2',votes:['判断'],info:['测试']
  }))
  return {charts:charts(),rows,notes:{finding:'测试',scope:'界面测试',stats:[['样本','12','数据'],['模拟','1','数据'],['样本','12','数据']],
           examples:[['测试',['L001','L002']]],caution:'版式检查'}}
}
test('No inline injection in the local reader, Unicode and numeric filters match',()=>{
  const demo=sample()
  demo.rows[0].review='</script><script>bad()</script>'
  const output=pack(demo)
  assert(!output.includes('bad()</script>'))
  assert.equal((output.match(/<script/g)||[]).length,2)
  const e=prepare(demo.rows)
  assert.equal(filter(e,{term:'Ｌ００４'}).length,1)
  assert.equal(filter(e,{rollback:'light'}).length,12)
  assert.equal(filter(e,{rollback:'hsl'}).length,0)
  assert.equal(filter(e,{term:'L001 L002 衣摆'}).length,2)
  assert.equal(filter(e,{source:'scene',control:'对比度'}).length,1)
  assert.equal(filter(e,{term:'L002',source:'scene'}).length,0)
  assert.equal(filter(e,{outcome:'revisit'}).length,1)
})
test('Inspect the 72 synthetic swatches and the case reader without network access',
 {skip:process.env.TOKI_MEITU_LAYOUT!=='1',timeout:180000},async()=>{
   const {chromium}=require('playwright')
   const executablePath=process.env.STUDIO_CHROMIUM||(fs.existsSync('/usr/bin/chromium')?'/usr/bin/chromium':undefined)
   const browser=await chromium.launch({executablePath,headless:true})
   try{
     const html=fixture?pack(sample()):fs.readFileSync(path.join(__dirname,'study.html'),'utf8')
     const p=await browser.newPage({offline:true,serviceWorkers:'block',acceptDownloads:false,locale:'zh-CN'})
     const errors=[]
     p.on('pageerror',e=>errors.push(e.message))
     await p.route('**/*',r=>{errors.push('network');return r.abort()})
     p.setDefaultTimeout(5000)
     await p.setContent(html)
     const data=await p.locator('#study').textContent().then(JSON.parse)
     assert.equal(data.rows.length,fixture?12:300)
     assert.equal(await p.locator('article').count(),6)
     assert.equal(await p.locator('#swatches button').count(),72)
     assert.equal(await p.locator('#setting option').count(),11)
     assert.equal(await p.locator('#greys option').count(),35)
     assert.equal(await p.locator('#readings .tone').count(),6)
     assert.match(await p.locator('#two-summary').textContent(),/192.*13.*200/)
     await p.locator('#range').selectOption('1')
     assert.match(await p.locator('#two-summary').textContent(),/248.*5.*251/)
     assert.match(await p.locator('#readings .tone').nth(3).textContent(),/纯白/)
     await p.locator('#greys').selectOption('18')
     assert.match(await p.locator('#readings .tone').nth(3).textContent(),/132\.9/)
     assert.match(await p.locator('#bars').textContent(),/175\.0/)
     await p.locator('#tones button').nth(2).click()
     assert.match(await p.locator('#bars').textContent(),/255\.0/)
     for(const k of ['base','mild','strong']){
        await p.locator('#model').selectOption(k)
        for(const v of Object.keys(data.charts.options)){
          await p.locator('#setting').selectOption(v)
          assert.doesNotMatch(await p.locator('#lab').textContent(),/undefined|NaN/)
        }
     }
     await p.locator('#model').selectOption('base')
     await p.locator('#setting').selectOption('stopB')
     await p.locator('#bound-test summary').click()
     assert.match(await p.locator('#bound-text').innerText(),/5、4、11.*剩 0.*14\.00.*25\.00/)
     await p.locator('#setting').selectOption('curve')
     assert.match(await p.locator('#bound-text').innerText(),/剩 12.*1\.00.*5\.00/)
     await p.locator('#setting').selectOption('together')
     assert(!await p.locator('#bound-test').isVisible())
     await p.locator('#tones button').nth(4).click()
     assert.match(await p.locator('#joint').textContent(),/37\.6/)
     assert.equal(await p.locator('#bars .swatch').count(),5)
     await p.locator('#setting').selectOption('red')
     await p.locator('#tones button').nth(3).click()
     assert.match(await p.locator('#adjacent').textContent(),/跨度 -35，亮度 \+9\.56.*跨度 -36，亮度 \+0\.35/)
     await p.locator('#tones button').nth(5).click()
     assert.match(await p.locator('#adjacent').textContent(),/跨度 -17.*跨度 0，亮度 0/)
     await p.locator('#tones button').nth(6).click()
     assert.match(await p.locator('#adjacent').textContent(),/跨度 -16/)
     await p.locator('#setting').selectOption('sat')
     assert(!await p.locator('#adjacent').isVisible())
     assert.equal(await p.locator('#joint').textContent(),'')
     assert.equal(await p.locator('#bars .swatch').count(),4)
     await p.locator('#setting').selectOption('together')
     const fits=async()=>assert.equal(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),true)
     for(const width of [320,390,540,720,768,830,1024,1360]){
       await p.setViewportSize({width,height:810})
       await p.locator('#clear').click()
       await p.locator('#next').click()
       assert.equal(await p.locator('article code').first().textContent(),'L007')
       await p.locator('#prev').click()
       await p.locator('#term').fill('Ｌ００１ Ｌ００２')
       assert.equal(await p.locator('article').count(),2)
       await p.evaluate(()=>document.querySelectorAll('details').forEach(e=>e.open=true))
       await fits()
       await p.locator('#clear').click()
       await p.locator('#source').selectOption('scene')
       await fits()
       assert.equal(await p.locator('article').count(),fixture?1:6)
     }
     await p.locator('#clear').click()
     await p.locator('#rollback').selectOption({index:1})
     const lookup=await p.locator('#rollback').inputValue()
     const expected=filter(prepare(data.rows),{rollback:lookup})
     assert.equal(await p.locator('article').count(),Math.min(expected.length,6))
     assert.equal(await p.locator('article code').first().textContent(),expected[0].id)
     await p.getByText(/^撤回检查/).first().click()
     await fits()
     await p.locator('#clear').click()
     await p.locator('#control').selectOption({index:1})
     const v=await p.locator('textarea').first().inputValue()
     assert.doesNotThrow(()=>parse(v))
     await p.locator('textarea').first().evaluate(el=>el.parentElement.open=true)
     await p.getByRole('button',{name:'选中整段'}).first().click()
     assert.equal(await p.locator('textarea').first().evaluate(e=>e.selectionEnd-e.selectionStart),v.length)
     for(const key of ['local','loss','revisit','retained','W','L','split']){
        await p.locator('#clear').click()
        await p.locator('#outcome').selectOption(key)
        const expected=filter(prepare(data.rows),{outcome:key}).length
        assert.equal(await p.locator('article').count(),Math.min(6,expected))
     }
     await p.locator('#clear').click()
     if(!fixture){
       await p.locator('#term').fill('秋林的暗树干')
       assert.equal(await p.locator('article').count(),1)
       assert.match(await p.locator('article h3').innerText(),/L042.*金叶/s)
       assert.doesNotMatch(await p.locator('article h3').innerText(),/动物/)
       await p.locator('#term').fill('六栏复看')
       assert.match(await p.locator('#notice').textContent(),/找到 99 张/)
       await p.locator('#term').fill('L236')
       assert.match(await p.locator('article').textContent(),/六栏复看.*银灰的水面/)
       await p.locator('#term').fill('L035')
       assert.doesNotMatch(await p.locator('article').textContent(),/六栏复看/)
       await p.locator('#term').fill('L252')
       assert.match(await p.locator('article').textContent(),/无法确定光源方向/)
       await p.locator('#clear').click()
     }
     await p.locator('#quick button').first().click()
     assert.equal(await p.locator('article').count(),data.notes.examples[0][1].length)
     await p.locator('#term').fill('没有符合条件的编号L0000')
     assert.equal(await p.locator('article').count(),0)
     assert.deepEqual(errors,[])
   }finally{await browser.close()}
 })
