'use strict'
const test = require('node:test')
const assert = require('node:assert/strict')
const fs = require('node:fs'), path = require('node:path')
const {execFileSync} = require('node:child_process')
const {Script} = require('node:vm')
const here = path.join(__dirname,'light-scenes')
const str = f=>fs.readFileSync(path.join(here,f),'utf8')
const read = f=>JSON.parse(str(f+'.json'))
const {search,words,roles,times} = require('./light-scenes/search.cjs')
const frames=read('field/frames'), pairs=read('japan/pairs'), paths=read('japan/paths')
const entries=a=>Object.entries(a), vs=a=>Object.values(a)
const size=a=>new Set(a).size, sum=a=>a.reduce((x,y)=>x+y,0)
const between=(a,v,b,margin=.001)=>assert(a-margin<=v&&v<=b+margin,[a,v,b].join(' '))
const eq=(v,a)=>assert.deepEqual(v,a)

test('93 studied references, 628 named regions and 14 pairs stay disjoint from the previous study',()=>{
  const old=read('../luoyang/frames')
  eq([old.length,frames.length,size(frames.map(f=>f.url))],[193,93,81])
  const refs=pairs.flatMap(a=>[a.before,a.after]).concat(paths.flatMap(s=>s.series))
  eq(refs.length,45)
  for(const k of ['sha256','grid24']) {
    assert([...refs,...frames].every(a=>/^[a-f0-9]{64}$/.test(a[k])))
    const main=new Set(refs.map(t=>t[k]))
    eq(main.size,42)
    for(const row of frames){assert(!main.has(row[k]));main.add(row[k])}
    assert(old.every(o=>!main.has(o[k])))
  }
  const boxes=read('field/boxes'), measures=read('field/measurements')
  eq([size(frames.map(r=>r.id)),vs(boxes).length,vs(measures).length],[93,93,93])
  const counts=[]
  for(const f of frames) {
    assert(f.url.startsWith('https://')&&f.image.startsWith('https://')&&f.check&&f.limit&&f.observation&&f.light&&f.framing)
    assert(roles.includes(f.role)&&times.includes(f.time))
    const m=measures[f.id]
    eq(Object.keys(m),Object.keys(boxes[f.id]))
    for(const [n,[x,y,r,b]] of entries(boxes[f.id])) {
      assert(x>=1&&y>=1&&r>x&&b>y&&r<f.size[0]&&b<f.size[1])
      const c=m[n], [red,green,blue]=c.rgb
      between(c.yAtOnePixel[0],c.y,c.yAtOnePixel[1],.01)
      between(c.y-.02,.2126*red+.7152*green+.0722*blue,c.y+.02)
      between(0,c.nearWhitePct,c.brightChannelPct);between(0,c.brightChannelPct,100)
      between(c.p10_50_90[0],c.p10_50_90[1],c.p10_50_90[2])
    }
    counts.push(vs(m).length)
  }
  eq(sum(counts),628)
  eq(roles.map(role=>frames.filter(f=>f.role===role).length),[35,14,7,7,2,10,9,9])
  eq(times.map(t=>frames.filter(f=>f.time===t).length),[17,4,3,41,26,2])
  eq([...new Set(frames.map(f=>f.series))].length,6)
})

test('filter roles and light before interpreting a rainy-day portrait',()=>{
  const ids=(q,v)=>search(frames,q,v).map(r=>r.id)
  eq(ids('雨夜便装人像'),['U01','U02','U03'])
  eq(ids('便服 / 人像 / 夜间',{weather:'雨中'}),['U02','U03'])
  eq(ids('便装 雨具线索 夜晚 人像'),['U01'])
  eq(ids('雨天 便装 夜晚 人像'),ids('雨夜便装人像'))
  eq(ids('ｆ８'),['F08'])
  eq(ids('餐食').sort(),['F01','F05','F12','F13','I15'])
  eq([ids('人像').length,ids('',{role:'人像',time:'白天'}).length,ids('夜晚便装双人').length],[56,9,5])
  eq(words('雨夜便装人像'),['夜晚','雨景','便装','人像'])
  eq(ids('猫咪'),ids('猫'))
  eq(ids('猫').length,3)
  eq(ids('夜晚 白天'),[])
})

test('match author pairs, retain ambiguous intervals and keep enlarged segments separate',()=>{
  eq([pairs.length,size(pairs.map(p=>p.url)),size(pairs.map(p=>p.author))],[14,9,9])
  eq(pairs.map(p=>p.id),read('japan/short').map(p=>p.id))
  const report=read('japan/measurements'), s=read('japan/trace')
  let anchors=[], n=0, ambiguous=0
  for(const p of pairs) {
    const r=report[p.id]
    assert(p.source&&p.check&&p.limit&&p.order&&p.url.startsWith('https://'))
    eq(Object.keys(p.regions),Object.keys(r.regions))
    anchors.push(...r.anchors)
    for (const [key,[a,b]] of entries(r.regions)) {
      const [lo,hi]=r.deltaY[key]
      between(lo,b.y-a.y,hi,.02)
      if(lo<=0&&hi>=0)ambiguous++
      n++
    }
  }
  eq([n,ambiguous,anchors.length,anchors.filter(a=>a.usable).length],[97,12,104,104])
  eq(report.J08.deltaY['白裙亮褶'],[-2.121,1.753])
  eq(paths.map(p=>[p.id,p.case,p.series.length]),[['SA','J09',2],['SB','J09',6],['SC','J14',7],['SD','J14',2]])
  const all=paths.flatMap(p=>p.series.map(t=>s[p.id][t.id]))
  anchors=all.flatMap(r=>r.anchors)
  eq([all.length,anchors.length,anchors.filter(a=>a.usable).length],[17,104,103])
  eq(sum(all.map(r=>vs(r.regions).length)),126)
  for (const r of all.flatMap(r=>vs(r.regions)))r.middle.forEach((v,k)=>between(r.low[k],v,r.high[k]))
})

test('rose fixed boxes and independent bands cover the same demonstration only twice',()=>{
  const r=read('rose/readings'), plan=read('rose/bands').rows
  eq(Object.keys(r.单图).length,9)
  for (const ab of ['3→8','4→5']){
    const hits=vs(r.变化).map(t=>t[ab].slice(-2))
    assert(hits.every(([u,v])=>u===v))
    eq(sum(hits.map(x=>x[0])),30203)
  }
  for (const a of vs(r.位置).flatMap(vs)){eq(a.slice(0,2),[0,0]);assert(a[2]>a[3])}
  eq(plan.length,9)
  eq(plan[0].bands.map(b=>b.n),[72078,3455,30597])
  for(const t of plan) {
    const [dark,,light]=t.bands
    assert(t.strongerFallInLight&&t.strongerRiseInDark&&t.hit[2])
    assert(dark.plus.deltaY[1]>light.plus.deltaY[2])
    assert(light.minus.deltaY[2]<dark.minus.deltaY[1])
    assert(light.plus.redDelta[1]>20&&light.plus.whitePct[2]<1)
  }
  const q=plan[0].bands[2]
  eq([q.redPct,q.plus.redPct[0],q.plus.whitePct[0]],[24.303,93.6759,0])
  const inc=require('./light-scenes/increment.cjs')
  eq([inc.length,...['direct','context','mixed'].map(k=>inc.filter(r=>r.kind===k).length)],[7,2,3,2])
  const direct=inc.filter(r=>r.kind==='direct')
  eq(direct.map(r=>r.tags[0]),['-HSL-明度-红色','+HSL-明度-红色'])
  eq(size(direct.flatMap(r=>r.urls)),1)
  const areas=read('brightness/readings').areas,tint=read('tint/measurements').regions
  for(const a of ['A4','D3']){
    assert(areas.D4.右上白桌.middle[1]>areas[a].右上白桌.middle[1])
    assert(areas.D4.黑白键盘.middle[1]<areas[a].黑白键盘.middle[1])
  }
  assert(tint.右上白桌.middle.T5[1]>tint.右上白桌.middle.W[1])
  assert(tint.鼠标.middle.T5[1]<tint.鼠标.middle.W[1])
})

test('honour measured hold drift with small steps and repeated values kept separate',()=>{
  const r=read('video/summary'),c=r.counts
  eq([c.clips,c.steps,c.studied,c.holds,c.windows,c.windowRegions,c.frames,c.seams],[5,44,42,68,110,737,576,47])
  eq([c.previousPairs,c.samePairs,c.differentPairs,c['1-3Pairs']],[26,1,25,15])
  eq(r.totals.baseAdjusted.d1,[219,137,4,95])
  eq(r.totals.baseAdjusted.allHigh,[455,0,0,0])
  eq(r.totals['1-3'].Y,[92,7,0,2])
  eq([r.totals.base.d1[3],r.totals.baseSunsetAdjusted.d1[3]],[101,7])
  const a=execFileSync('python3',['-B','video/compare.py','--check'],{cwd:here,encoding:'utf8'})
  assert(a.trim().length>0)
  const p=read('video/paired')
  eq(p.all.sameY,[220,25])
  eq([p.all.pairs,p.all.shared],[781,19])
  eq(p.strict.opposite,[21,5])
  eq(p.remainingThree.opposite,[9,2])
  eq(p.steps.filter(x=>!x.keyframes.length&&x.longStart&&vs(x.pairs).includes('opposite'))
    .map(x=>x.clip+'_'+x.step),['hat_1','hat_7','flower_1','blossom_2','duo_3'])
  assert(!p.steps.some(x=>Object.keys(x.pairs).includes('face/cheek')))
  execFileSync('python3',['-B','video/paired.py','--check'],{cwd:here})
})

test('build an offline, self-contained guide from the same catalog',()=>{
  const html=execFileSync('python3',['-B','-c','import guide;print(guide.generate())'],{cwd:here,encoding:'utf8',maxBuffer:2<<20})
  eq((html.match(/<article class="sheet/g)||[]).length,15)
  assert(!/<(?:img|iframe|video|source|audio|link)\b/i.test(html))
  assert(!/\/workspace\/|localhost|xsec_token|https?:\/\/127\./i.test(html))
  assert(html.includes('93 张公开成片')&&html.includes('LS-roseMinus')&&html.includes('J14'))
  assert(html.includes(str('search.cjs').split('if (typeof module')[0]))
  new Script(html.split('<script>')[1].split('</script>')[0])
})
