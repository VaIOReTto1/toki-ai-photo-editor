'use strict'
// Optional. Offline Chromium, no external page or system clipboard access.
const path=require('node:path'),fs=require('node:fs'),test=require('node:test'),assert=require('node:assert/strict')
test('read the local case book in phone and desktop widths, with copy disabled',{skip:process.env.TOKI_MEITU_LAYOUT!=='1',timeout:95000},async()=>{
 const {chromium}=require('playwright')
 const executablePath=process.env.STUDIO_CHROMIUM||(fs.existsSync('/usr/bin/chromium')?'/usr/bin/chromium':undefined)
 const browser=await chromium.launch({executablePath,headless:true})
 try{
  const html=fs.readFileSync(path.join(__dirname,'meitu-book.html'),'utf8')
  const p=await browser.newPage({offline:true,serviceWorkers:'block',acceptDownloads:false,locale:'zh-CN'})
  const issues=[]
  p.on('pageerror',e=>issues.push('JS '+e.message))
  await p.route('**/*',r=>{issues.push('resource requested');return r.abort()})
  await p.evaluate(()=>Object.defineProperty(navigator,'clipboard',{value:undefined,configurable:true}))
  p.setDefaultTimeout(5000)
  await p.setContent(html)
  assert.equal(await p.locator('#scores button').count(),3)
  assert.equal(await p.locator('article').count(),8)
  const fits=async()=>assert.equal(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),true)
  for(const width of [320,390,768,820,1200]){
    await p.setViewportSize({width,height:810})
    await p.locator('#reset').click()
    await fits()
    await p.locator('#scores button').first().click()
    await p.locator('#what').selectOption('split')
    assert((await p.locator('article').count())>0)
    await p.locator('#reset').click()
    await p.locator('#q').fill('Ｍ０１２ M102')
    assert.equal(await p.locator('article').count(),2)
    assert.equal(await p.locator('textarea').count(),1)
    for(const x of await p.locator('article summary').all())await x.click()
    await fits()
    await p.locator('.tools button').click()
    const area=p.locator('textarea')
    assert(await area.evaluate(z=>z.value.startsWith('亮度 ')&&z.selectionStart===0&&z.selectionEnd===z.value.length))
    assert(await p.locator('.tools .hint').isVisible())
    await p.locator('#reset').click()
    await p.locator('#next').click()
    assert.equal(await p.locator('article code').first().textContent(),'M009')
  }
  assert.deepEqual(issues,[])
 }finally{await browser.close()}
})
