"""Exercise the offline guide in an isolated browser without requesting an external asset."""
from pathlib import Path
import argparse
import json
import shutil
from playwright.sync_api import sync_playwright
from guide import HERE, generate

def check(out=None):
    if out:
        out.mkdir(parents=True,exist_ok=True)
    d=json.loads((HERE/'video/summary.json').read_text(encoding='utf8'))
    html=generate()
    with sync_playwright() as p:
        b=p.chromium.launch(headless=True,executable_path=shutil.which('chromium'))
        page=b.new_page(viewport={'width':360,'height':830},locale='zh-CN')
        errs=[]; blocked=[]
        page.on('pageerror',lambda x: errs.append(str(x)))
        page.on("console",lambda o: errs.append(o.text[:80]) if o.type=='error' else None)
        page.route('**/*',lambda route:(blocked.append(route.request.url),route.abort()))
        page.set_content(html,wait_until="load")
        print('Guide loaded',errs)
        assert page.evaluate('document.body.classList.contains("ready")')
        def shot(name):
            page.evaluate("window.scrollTo(0,0)")
            if out: page.screenshot(path=str(out/(name+'.png')))
        def click(v):page.locator('[data-view="'+v+'"]').click()
        for v in ['ctrl','video','pair','field']:
            click(v)
            assert page.locator('#results').inner_text().strip()
            shot(v)
            if v=='field':
                m=page.locator('#mapU03')
                m.evaluate("el=>el.parentElement.open=true")
                m.locator('button').nth(2).click()
                m.evaluate('el=>el.scrollIntoView()')
                if out: page.screenshot(path=str(out/'map.png'))
            if v=='video':
                t=page.locator('.trendgroup')
                t.evaluate('el=>{el.open=true;el.scrollIntoView()}')
                page.select_option('#partA',index=3)
                if out: page.screenshot(path=str(out/'trend.png'))
        print("Initial",errs,blocked,flush=True)
        assert not errs and not blocked
        test=page.evaluate("""()=>{
  const qs=s=>document.querySelector(s),qa=s=>[...document.querySelectorAll(s)],
       nav=s=>qs('[data-view="'+s+'"]').click(),
       set=(id,val,ev='change')=>{const b=document.getElementById(id);b.value=val; b.dispatchEvent(new Event(ev,{bubbles:true}))},
       check=(b,n)=>{if(!b)throw new Error(n)},
       label=(name)=>{const w=document.documentElement.scrollWidth-innerWidth;if(w>1)throw Error(name+' width '+w);check(!/undefined|NaN|\\[object Object\\]/.test(qs('#results').innerText),name)}
  const counts={nav:0,ctrl:0,pair:0,spot:0,field:0,rows:0}
  nav('home')
  for (let el of qa('.sheet .hop')){el.click();label(el.dataset.jump);check(qs('#results').innerText.trim(),el.dataset.jump);nav('home');counts.nav++}
  nav('ctrl')
  for(const [tag,id,target] of [['+暗部','V-duo-4','+22'],['-亮度','V-duo-1','−21'],['-饱和度','V-duo-6',''],['+HSL-色相-绿色','V-flower-9',''],['-HSL-饱和度-绿色','V-flower-10',''],['+HSL-明度-绿色','V-flower-11',''],['+智能补光','V-blossom-1','第二档']]){
    set('direction',tag)
    const r=qa('#results article').find(x=>x.querySelector('h3').textContent.includes(id))
    check(Boolean(r),id)
    const button=r.querySelector('button')
    if(target){
     button.click()
     check(qs('#meta').textContent.includes('→ '+target),'wrong sign '+id)
     if(id==='V-blossom-1')check(!qs('#results').textContent.includes('→ +2　'),'fill scale')
     nav('ctrl')
    }else check(!button&&r.innerText.includes('中途拖过'),'unheld '+id)
  }
  for(const [tag,[grade,...refs]] of Object.entries(db.directions)){
    set('direction',tag)
    check(qa('#results article').length===refs.length,'wrong refs '+tag)
    check(qs('#meta').innerText.includes(grade),'grade '+tag);label(tag);counts.ctrl++
  }
  qs('[data-scope="all"]').click()
  check(qa('#results article').length===180,'full index');label('full index')
  check(qa('#results article').find(x=>x.innerText.startsWith('S-red')).innerText.includes('目标稀少'),'rare')
  set('phrase','LS-','input');check(qa('#results article').length===7,'LS-')
  nav('pair')
  for(const q of db.pairs) {
   set('pair',q.id);label(q.id)
   check(qa('#results .ranges').length===Object.keys(q.readings.regions).length,'pair rows'+q.id)
   counts.pair++
   for(const g of db.stages.filter(g=>g.case===q.id)) {
    set('segment',g.id)
    for(const k of Object.keys(g.series[0].readings)) {
     set('spot',k)
     for(let z=0;z<8;z++){set('metric',z);check(qa('#results tbody tr').length===g.series.length,'trace '+k);counts.spot++}
     label(g.id+' spot '+k)
    }
   }
  }
  nav('field')
  qs('button[data-scene=""]').click()
  for(let i=0;i<10;i++) {
   counts.field+=qa('#results article').length
   for(const btn of qa('[data-pin]')){
     btn.click()
     check(btn.closest('.map').querySelector('.pinread').textContent.includes(btn.textContent),'pin name '+btn.textContent)
     check(btn.closest('.map').querySelectorAll('i.focus').length===1,'pin focus count')
   }
   for(let a of qa('#results details'))a.open=true
   counts.rows+=qa('#results tbody tr').length
   label('field '+i)
   qs('[data-page="1"]').click()
  }
  check(counts.rows===628&&counts.field===93,'field coverage')
  for(let [q,count] of [['雨夜便装人像',3],['夜晚便装双人',5],['猫',3],['餐食',5],['水族馆',8],['不可能存在的测试',0],['I10',1]]){
   set('query',q,'input');check(qa('#results article').length===count,'field keyword '+q)
  }
  set('query','','input');set('role','人像');set('time','白天')
  check(qa('#results article').length===9,'field time')
  return counts
 }""")
        assert test==dict(nav=14,ctrl=76,pair=14,spot=232,field=93,rows=628)
        print(test,flush=True)
        assert not errs,errs[:4]
        comp=page.evaluate("""()=>{
  const qs=s=>document.querySelector(s), qa=s=>[...document.querySelectorAll(s)]
  const change=(id,value)=>{const b=document.getElementById(id);b.value=value;b.dispatchEvent(new Event('change',{bubbles:true}))}
  qs('[data-view="video"]').click()
  const a=()=>Array.from({length:8},()=>[0,0,0,0]), sums=[a(),a(),a()]
  let visits=0
  for(let [key,v] of Object.entries(db.videos)) {
   change('clip',key)
   for(let i=0;i<v.regions.length;i++) {
     change('partA',i)
     for(let j=0;j<v.regions.length;j++){
       change('partB',j)
       if(qs('#partA').value===qs('#partB').value || qa('#trend tbody tr').length!==v.steps.length || /undefined|NaN/.test(qs('#trend').textContent))throw new Error('two positions '+key)
     }
   }
   for(const step of new Set(v.windows.map(x=>x.step))) {
    change('step',step)
    const w=v.windows.filter(x=>x.step===step)
    for(let n=1;n<w.length;n++) {
     change('ending',n)
     for(let mode of (n===1?[0]:[0,1])) {
      change('reference',mode?'prev':'start')
      visits++
      const d=Math.abs(w[n].value-w[n-1].value)
      for(let k=0;k<8;k++) {
       change('metric',k)
       const stats=qa('#results .ranges .label')
       if(stats.length!==v.regions.length)throw Error('window '+key+' '+step)
       for (let r of stats) {
        const c=['区间相交','未超波动','短窗口','本次可分'].indexOf(r.textContent)
        if(c<0)throw Error(r.textContent)
        sums[mode][k][c]++
        if(mode&&d>0&&d<=3)sums[2][k][c]++
       }
      }
     }
    }
   }
  }
  return [visits,...sums]
 }""")
        print("Checked",comp[0],"time-window comparisons")
        assert comp[0]==94
        assert comp[1]==list(d['totals']['baseAdjusted'].values()),comp[1]
        assert comp[2]==list(d['totals']['previousAdjusted'].values()),comp[2]
        assert comp[3][0][-1]==2
        for width in [320,375,428,768,1280]:
            page.set_viewport_size({"width":width,"height":810})
            for v in ['video','home','field','ctrl','pair']:
                click(v)
                result=page.evaluate('''()=>{for (const d of document.querySelectorAll("details"))d.open=true; return [document.documentElement.scrollWidth-innerWidth,[...document.querySelectorAll("a")].filter(x=>!/^(https:\\/\\/|#p\\d{2}$)/.test(x.getAttribute("href"))).length]}''')
                assert result==[0,0],(width,v,result)
        print('Screens and states',errs[:5],blocked[:3])
        assert not errs and not blocked
        b.close()


if __name__ == '__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--screenshots',type=Path)
    check(cli.parse_args().screenshots)
