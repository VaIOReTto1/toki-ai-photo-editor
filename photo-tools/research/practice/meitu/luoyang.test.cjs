'use strict'

const test = require('node:test')
const assert = require('node:assert/strict')
const fs = require('node:fs'), path = require('node:path')
const {execFileSync} = require('node:child_process')
const cwd = path.join(__dirname,'luoyang')
const text = name => fs.readFileSync(path.join(cwd,name),'utf8')
const read = name => JSON.parse(text(name+'.json'))
const frames = read('frames'), scenes = read('scenes')
const boxes = read('boxes'), measurements = read('measurements')
const {query,times,roles,compare,portraits} = require('./luoyang/search.cjs')
const byId = Object.fromEntries(frames.map(r => [r.id,r]))
const run = (cmd,args) => execFileSync(cmd,args,{cwd,encoding:'utf8',maxBuffer:4000000})
const select = term => query(frames,term).map(x => x.id)

test('洛阳实拍有可核对的图源、版本与题注，图库不保存照片', () => {
  assert.equal(frames.length,193)
  assert.equal(new Set(frames.map(x=>x.url)).size,89)
  assert.equal(new Set(frames.map(x=>x.category)).size,14)
  for (const key of ['id','image','sha256','grid24']) {
    assert.equal(new Set(frames.map(x=>x[key])).size,frames.length,key)
  }
  const articles = new Set(['www.chinanews.com','www.chinanews.com.cn','sou.chinanews.com.cn','you.ctrip.com'])
  const sources = new Set(['image1.chinanews.com.cn','i2.chinanews.com','i2.chinanews.com.cn','www.chinanews.com.cn','dimg04.c-ctrip.com'])
  for (const r of frames) {
    assert.match(r.id,/^[A-Z]{1,2}\d\d$/)
    for(const k of ['title','url','figure','observation','check','site','light','wear']) assert.ok(r[k]?.trim(),r.id+' '+k)
    assert.ok(times.includes(r.time) && roles.slice(1).includes(r.role))
    const page = new URL(r.url), image = new URL(r.image)
    assert.equal(page.protocol,'https:')
    assert.equal(image.protocol,'https:')
    assert.ok(articles.has(page.hostname) && sources.has(image.hostname))
    assert.ok(!image.search || image.search==='?proc=autoorient')
    for (const k of ['sha256','grid24']) assert.match(r[k],/^[a-f0-9]{64}$/)
    assert.ok(r.size.length===2 && r.size.every(n=>Number.isInteger(n)&&n>=24))
  }
  assert.ok(!byId.BM06)
  assert.deepEqual(fs.readdirSync(cwd,{recursive:true}).filter(x=>/\.(?:png|jpg|jpeg|webp|raw|gif|mp4|avif)$/i.test(x)),[])
})

test('各时段分开计数，活动、衣着、人像、背影和纪实不能混用', () => {
  const counts = times.map(t => [t,select(t).length,...['单人','双人','多人','纪实','背影','剪影','环境','景物'].map(v=>select(t+' '+v).length)])
  assert.deepEqual(counts,[
    ['白天',94,17,9,3,14,4,1,18,28],['入暮',1,0,0,0,1,0,0,0,0],
    ['蓝调',15,0,1,1,2,0,0,5,6],['夜晚',70,12,6,7,16,4,3,9,13],['室内',13,6,1,0,1,1,0,3,1]
  ])
  for(const [q,n] of Object.entries({
    人像:63,白天人像:29,夜晚人像:25,蓝调人像:2,室内人像:7,白天风景:28,暮光:16,活动:46,活动人像:13,
    洛邑古城夜晚人像:10,夜晚人像排除活动:19,白马寺夜晚人像:0,白马寺夜晚纪实:2,老君山晚上人像:0,
    龙门夜晚人像排除活动:0,夜游合影便服:4,夜晚双人:6,白天便装人像:7,洛阳博物馆室内人像:4,室内书店人像:2
  })) assert.equal(select(q).length,n,q)
  assert.deepEqual(select('洛阳古刹白天人像'),['BM01','BM04'])
  assert.deepEqual(select('雨天 双人'),['LM09'])
  assert.deepEqual(select('洛阳民俗博物馆白天背影'),['S15'])
  assert.deepEqual(select('夜景 人像 便装'),['P01','P02','P03','P04','P05'])
  assert.equal(new Set(query(frames,'夜景 人像 便装').map(x=>x.url)).size,1)
  assert.equal(query(frames,'',{category:'古城与水巷',role:'人像',time:'夜晚',wear:'便装',event:'排除活动'}).length,3)
  const cli = ['../../../../skills/film-room/find.cjs']
  assert.match(run(process.execPath,[...cli,'美图','洛阳','C50','--full']),/明暗顺序对选点敏感/)
  assert.match(run(process.execPath,[...cli,'洛阳','夜晚','双人']),/匹配 6 个图件/)
})

test('逐框检查取样范围、分位、通道和一像素的明暗顺序', () => {
  assert.deepEqual(Object.keys(measurements).sort(),Object.keys(byId).sort())
  assert.deepEqual(Object.keys(boxes).sort(),Object.keys(byId).sort())
  let n=0, pairs=0, stable=0, faceScenePairs=0, faceSceneStable=0
  for(const [id,regions] of Object.entries(measurements)) {
    const [w,h] = byId[id].size
    assert.deepEqual(Object.keys(boxes[id]),Object.keys(regions))
    const all = Object.values(regions)
    for(const [label,r] of Object.entries(regions)) {
      const box = boxes[id][label], [x,y,x2,y2] = box
      assert.ok(box.every(Number.isInteger) && x>0 && y>0 && x2<w && y2<h && Math.min(x2-x,y2-y)>=6)
      const [a,b,c] = r.rgb
      assert.ok(r.rgb.every(v=>v>=0&&v<=255))
      assert.ok(Math.abs(a*0.2126+b*0.7152+c*0.0722-r.y)<0.011)
      const [p,m,q] = r.p10_50_90
      assert.ok(0<=p && p<=m && m<=q && q<=255)
      const [low,high] = r.yAtOnePixel
      assert.ok(0<=low && low<=r.y && r.y<=high && high<=255)
      assert.ok(0<=r.nearWhitePct && r.nearWhitePct<=r.brightChannelPct && r.brightChannelPct<=100)
      n++
    }
    for(let i=0;i<all.length;i++) for(let j=i+1;j<all.length;j++) {
      const a=compare(all[i],all[j]), b=compare(all[j],all[i])
      assert.ok(a.low<=a.gap && a.gap<=a.high && a.low===-b.high && a.high===-b.low)
      assert.equal(a.brighter, a.low>0?1:a.high<0?2:0)
      pairs++
      if (a.brighter) stable++
      if (portraits.includes(byId[id].role)) {
        faceScenePairs++
        if (a.brighter) faceSceneStable++
      }
    }
  }
  assert.deepEqual([n,pairs,stable,faceScenePairs,faceSceneStable],[1021,2226,2180,910,881])
  assert.equal(measurements.S17.红墙.brightChannelPct,78.76)
  assert.equal(measurements.S17.红墙.nearWhitePct,0)
  assert.equal(measurements.G18.白内层.nearWhitePct,99.25)
})

test('双人、多人仅比选中的两处，未选的样本不作亮度推断', () => {
  const {cases,selected,uncertain,render} = require('./luoyang/groups.cjs')
  assert.deepEqual(Object.keys(read('groups')).sort(),select('合照').sort())
  assert.deepEqual([cases.length, selected.length, uncertain.length],[28,20,6])
  assert.deepEqual(uncertain.map(x=>x.row.id),['C30','C33','C50','C53','LM13','P05'])
  for (const x of selected) {
    assert.equal(x.pair.length,2)
    assert.ok(x.pair.every(label=>/脸|颊|面部/.test(label)))
    assert.notEqual(x.pair[0],x.pair[1])
  }
  assert.equal(render(),text('groups.md'))
  assert.deepEqual(compare(measurements.C50.左颊,measurements.C50.右颊),{gap:-4.98,low:-13.37,high:0.83,brighter:0})
  assert.deepEqual(compare(measurements.P01.左边脸颊,measurements.P01.右边脸颊),{gap:18.97,low:14.66,high:22.57,brighter:1})
})

test('手册目录、分区示例、时段标注和公开链接可从记录重建', () => {
  assert.equal(scenes.length,28)
  for(const s of scenes) {
    assert.equal(s.examples.length,2)
    assert.ok(s.examples[0].id!==s.examples[1].id && s.stop && s.intent && s.framing)
    for (const e of s.examples) {
      assert.ok(byId[e.id])
      assert.equal(new Set(e.patches).size,3)
      for(const k of e.patches) assert.ok(measurements[e.id][k])
    }
    for (const id of s.more) assert.ok(byId[id])
  }
  const html=run('python3',['-B','-c','from guide import generate; print(generate())'])
  assert.equal([...html.matchAll(/<article class="entry" id=/g)].length,193)
  assert.equal([...html.matchAll(/class="group-note"/g)].length,28)
  assert.ok(!/<img\s|<script[^>]+src=|\{\{[a-z]+/i.test(html))
  const ids = new Set([...html.matchAll(/ id="([^"]+)"/g)].map(m=>m[1]))
  for (const match of html.matchAll(/href="#([^"]+)"/g)) assert.ok(ids.has(match[1]),match[1])
  run('python3',['-B','guide.py','--check'])
})

test('人像、昼夜、实拍章节三个入口均可追溯到两张独立照片', () => {
  const html = run('python3',['-B','-c','from guide import generate; print(generate())'])
  const choices = [...html.matchAll(/<option value="([A-Z]+\d+)\/([A-Z]+\d+)" data-advice="([^"]+)"/g)]
  const days = choices.slice(8,19)
  assert.equal(choices.length,8+11+28)
  for (const [i,[,a,b,note]] of choices.entries()) {
    assert.ok(byId[a] && byId[b] && a!==b && note.length>8)
    if (i<8) assert.ok([a,b].every(id=>portraits.includes(byId[id].role)))
    if (i>=19) assert.deepEqual([a,b],scenes[i-19].examples.map(x=>x.id))
  }
  assert.ok(days.every(([,a,b])=>byId[a].time==='白天' && byId[b].time==='夜晚'))
  assert.deepEqual([...html.matchAll(/data-atlas="(\d+)"/g)].map(m=>+m[1]),days.map((_,i)=>i))
  assert.deepEqual([...html.matchAll(/data-spread="(\d+)"/g)].map(m=>+m[1]),scenes.map((_,i)=>i+1))
  assert.match(html,/id="together" hidden/)
  assert.doesNotMatch(html,/<img\s|<script[^>]+src=|url\(https?:/i)
  for (const filename of ['search.cjs','filter.js','compare.js']) run(process.execPath,['--check',filename])
})

test('美图旧录屏单独复算，新的图文另行计量', () => {
  const p = read('pairs')
  assert.deepEqual(JSON.parse(run('python3',['-B','pairs.py'])),p)
  assert.equal(p.recordings.length,42)
  assert.equal(p.recordings.flatMap(r=>r.readings).length,114)
  assert.equal(Object.keys(p.nightScreenshotGaps).length,4)
  for(const item of p.recordings) for(const [,frames,a,b,d,l,h] of item.readings)
    assert.ok(frames.length && Math.abs(a-b-d)<0.00002 && l<=d && d<=h)
  const more=read('more/checks/readings'), photos=read('more/checks/assets').images
  assert.equal(Object.keys(photos).length,5)
  assert.deepEqual(Object.values(more).map(o=>Object.keys(o).length),[10,10,10,10])
  assert.equal(more['J1-J2'].左上墙面.Y.diff,-95.27)
  assert.equal(more['J3-left-right'].左上墙面.Y.diff,32)
  const thai=Object.values(more['T1-right-T2'])
  assert.equal(thai.filter(o=>o['R-B'].range[1]<0).length,8)
  assert.equal(thai.filter(o=>o.Y.range[0]<=0 && o.Y.range[1]>=0).length,10)
})
