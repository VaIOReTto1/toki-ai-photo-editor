"""Exercise all local guide modes with no external requests. Optional in metadata-only checkouts."""
import shutil
from playwright.sync_api import sync_playwright
from guide import generate,pages
from print_guide import SIZES

AUDIT=r"""async () => {
 const faults=[]
 const by=id=>document.getElementById(id)
 let count=0
 function check(test,label){if(!test)faults.push(label)}
 function measure(label){
   count++
   const extra=document.documentElement.scrollWidth-innerWidth
   if(extra>1)faults.push([label,'overflow',extra])
   const t=by('result').textContent+by('head').textContent+by('status').textContent
   check(!/undefined|\[object Object\]|NaN/.test(t),label+' content')
   for(const a of document.querySelectorAll('#result a')){
     check(a.protocol==='https:'&&a.rel.includes('noreferrer')&&a.rel.includes('noopener'),label+' links')
   }
 }
 const click=id=>document.querySelector('[data-view="'+id+'"]').click()
 function change(id,index){
    const sel=by(id)
    sel.selectedIndex=index
    sel.dispatchEvent(new Event('change'))
 }
 function contains(text){return by('result').textContent.includes(text)}
 check(document.body.classList.contains('ready'),'not ready')
 click('book')
 measure('book')
 change('jump',6)
 check(by('jump').value==='p7','page choice')
 for(const s of Array.from(document.querySelectorAll('.hop'))){
    s.click()
    const [name,key]=s.dataset.open.split('.')
    check(by('book').hidden&&!by('tool').hidden,'book to '+name)
    if(name==='case')check(by('pair').value===key,key)
    if(name==='dir')check(by('param').value===key.slice(1),key)
    measure(s.dataset.open)
    click('book')
 }
 click('case')
 for(let i=0;i<31;i++){
    change('pair',i)
    const v=db.cases[i]
    check(by('area1').value!==by('area2').value,'different areas '+i)
    check(by('result').querySelectorAll('details').length===(v.orderKnown?2:1),'colour panel '+i)
    const t=by('result').querySelector('table')
    check(t.tBodies[0].rows.length===v.labels.length,'stages '+v.id)
    check(by('result').querySelectorAll('.sample i').length===v.labels.length*2,'samples '+v.id)
    const ctx=Array.from(by('result').querySelectorAll('details'))
    ctx.forEach(n=>n.open=true)
    measure('case '+v.id)
    for(let j=0;j<Object.keys(v.regions).length;j++){
      change('area1',j)
      check(by('area1').value!==by('area2').value,'overlap '+v.id)
      measure(v.id+' area '+j)
    }
 }
 click('city')
 for(let i=0;i<28;i++){
    change('city',i)
    check(contains(db.city[i].framing),'framing '+i)
    check(by('result').querySelectorAll('a').length===4,'two sources '+i)
    measure('city '+i)
 }
 click('dir')
 for(const d of db.directions){
    const k=checks.keys.indexOf(d.key.slice(1))
    check(k>=0,'missing '+d.key)
    change('param',k)
    if(d.key[0]==='-')by('filter').querySelectorAll('button')[1].click()
    check(contains(d.watch)&&contains(d.guard),'direction '+d.key)
    check(by('result').querySelectorAll('.block').length===d.ids.length,'related '+d.key)
    measure(d.key)
 }
 click('quiz')
 for(let i=0;i<db.quiz.length;i++){
   change('question',i)
   const q=db.quiz[i]
   const pick=j=>by('result').querySelectorAll('.chooser')[j].click()
   pick((q[6]+1)%3)
   check(contains(q[5])&&contains(q[8]),'explanation '+i)
   check(!by('result').querySelector('.picked.right'),'wrong '+i)
   measure('question '+i)
   by('result').querySelectorAll('.row button')[1].click()
   pick(q[6])
   check(by('result').querySelector('.picked.right'),'right '+i)
   by('result').querySelectorAll('.row button')[2].click()
   measure('related '+i)
   click('quiz')
   check(by('question').selectedIndex===i&&contains(q[8]),'resume '+i)
   by('result').querySelector('.row button').click()
   check(by('question').selectedIndex===(i+1)%db.quiz.length,'next '+i)
 }
 check(by('status').textContent.includes(db.quiz.length+' / '+db.quiz.length),'trial progress')
 click('meter')
 measure('meter')
 const fixture=document.createElement('canvas')
 fixture.width=540
 fixture.height=405
 const ctx=fixture.getContext('2d')
 for(const [i,n]of [34,120,248].entries()){
   ctx.fillStyle='rgb('+[n,n,n].join(',')+')'
   ctx.fillRect(i*180,0,180,405)
 }
 const png=await new Promise(done=>fixture.toBlob(done))
 const dt=new DataTransfer()
 dt.items.add(new File([png],'example.png',{type:'image/png'}))
 const choose=by('localphoto')
 function trigger(){
   choose.files=dt.files
   choose.dispatchEvent(new Event('change'))
 }
 trigger()
 for(let i=0;i<80&&!by('localview');i++)await new Promise(ok=>setTimeout(ok,10))
 const sampleView=by('localview')
 if(!sampleView)faults.push(['no preview',by('status').textContent])
 else{
   const box=sampleView.getBoundingClientRect()
   for(const x of [.13,.51,.83]){
      sampleView.dispatchEvent(new MouseEvent('click',{clientX:box.left+x*box.width,clientY:box.top+box.height/2,bubbles:true}))
   }
   check(by('patches').querySelectorAll('tbody tr').length===3,'three regions')
   check(contains('34–34')&&contains('120–120')&&contains('248–248'),'exact means')
   check(contains('① 减 ② 为 -86'),'gap')
   measure('three points')
   change('side',2)
   const entry=by('across')
   entry.value=0
   entry.dispatchEvent(new Event('input'))
   check(by('patches').querySelectorAll('tbody tr').length===3,'range')
   for(const d of by('result').querySelectorAll('details'))d.open=true
   measure('range')
   const late=by('secondphoto')
   async function supply(value){
     const transfer=new DataTransfer()
     transfer.items.add(new File([value],'compare.png',{type:'image/png'}))
     late.files=transfer.files
     late.dispatchEvent(new Event('change'))
     for(let i=0;i<100&&by('secondmsg')?.textContent.includes('正在');i++)await new Promise(done=>setTimeout(done,10))
   }
   const firstpixel=()=>sampleView.getContext('2d').getImageData(25,100,1,1).data[0]
   fixture.width=538
   await supply(await new Promise(done=>fixture.toBlob(done)))
   check(by('secondmsg').textContent.includes('像素尺寸')&&firstpixel()===34,'wrong size')
   fixture.width=540
   await supply(await new Promise(done=>fixture.toBlob(done)))
   check(by('secondmsg').textContent.includes('透明像素'),'opacity')
   for(const [i,n]of [46,100,230].entries()){
     ctx.fillStyle='rgb('+[n,n,n].join(',')+')'
     ctx.fillRect(i*180,0,180,405)
   }
   const second=await new Promise(done=>fixture.toBlob(done))
   await supply(second)
   check(by('confirmalign').disabled&&firstpixel()===34&&by('bothframes').textContent==='','manual check')
   by('viewsecond').click()
   check(firstpixel()===46&&!by('confirmalign').disabled&&by('bothframes').textContent==='','preview')
   by('confirmalign').click()
   const lookup=()=>Array.from(by('patches').querySelectorAll('tbody tr'),r=>Array.from(r.cells,c=>c.textContent))
   check(by('bothframes').textContent.includes('整张亮度变化')&&lookup()[0][3]==='+12'&&lookup()[3][3]==='+32','stationary measurements')
   measure('pair result')
   by('viewfirst').click()
   check(firstpixel()===34,'original pixel')
   by('confirmalign').click()
   check(lookup().length===3,'rollback')
   by('viewsecond').click()
   by('removesecond').click()
   check(!late.files.length&&firstpixel()===34&&by('bothframes').textContent==='','remove second')
   await supply(png)
   by('viewsecond').click()
   by('confirmalign').click()
   check(lookup().length===6&&lookup().every(r=>r[3]==='0'),'identity')
   measure('same picture')
   by('filter').querySelector('button').click()
   check(!by('localview')&&!by('localphoto').files.length,'cleared')
   trigger()
   click('city')
   await new Promise(done=>setTimeout(done,40))
   check(!by('localview')&&by('city'),'drop in-flight image')
 }
 click('paste')
 function submit(s){
    by('params').value=s
    by('params').dispatchEvent(new Event('input'))
    by('filter').querySelector('.primary').click()
 }
 const sample='暗部 +8\n高光 −12'
 submit(sample)
 check(contains('组合里先查哪里')&&contains('哪块亮纹'),'pair inspection')
 measure('pairs')
 by('result').querySelector('.row button').click()
 check(['暗部','高光'].includes(by('param').value),'paste link')
 click('paste')
 check(by('params').value===sample&&contains('哪块亮纹'),'memory')
 submit('亮度 0')
 check(contains('所列项目都为零'),'zero')
 for(const bad of ['<img src="invalid"> +2','曲线 +1','亮度 +10\n亮度 +9','颗粒 -1','亮度 +101','亮度+2','HSL-明度-粉色 +2']){
    submit(bad)
    check(by('status').textContent.includes('核对美图')&&!by('result').childElementCount,'reject '+bad)
 }
 const all=checks.keys.map(key=>key+' +2').join('\n')
 submit(all)
 check(by('result').querySelectorAll('button').length===43,'all directions')
 measure('paste all')
 by('filter').querySelectorAll('button')[1].click()
 check(by('params').value===''&&!by('result').childElementCount,'clear')
 click('book')
 return {width:innerWidth,count,faults}
}"""


def verify():
    html=generate()
    with sync_playwright() as playwright:
        browser=playwright.chromium.launch(executable_path=shutil.which('chromium'),headless=True)
        try:
            page=browser.new_page(locale="zh-CN",viewport={"width":375,"height":812})
            errors=[]
            page.on('pageerror',lambda exc:errors.append(str(exc)))
            page.on("request",lambda request:errors.append(request.url[:80]))
            page.route("**/*",lambda route:route.abort())
            for width in SIZES:
                page.set_viewport_size({"width":width,"height":812})
                # Reset lexical bindings and exercise navigation from an entirely new page.
                page.goto('about:blank')
                page.set_content(html,wait_until='load')
                page.evaluate('document.fonts.ready')
                assert page.locator('.sheet').count()==len(pages())
                result=page.evaluate(AUDIT)
                print(width,result['count'],result['faults'][:15],errors[:3],flush=True)
                if result['faults'] or errors:raise ValueError('Check local guide')
            print('Checked sections, table updates, interactions, memory and network isolation.')
        finally:
            browser.close()


if __name__=='__main__':
    verify()
