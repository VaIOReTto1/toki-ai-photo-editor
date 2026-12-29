'use strict'
const test = require('node:test')
const assert = require('node:assert/strict')
const fs = require('node:fs')
const path = require('node:path')
const {execFileSync} = require('node:child_process')
const {Script} = require('node:vm')
const folder=path.join(__dirname,'turning-points')
const str = f=>fs.readFileSync(path.join(folder,f),'utf8')
const read = f=>JSON.parse(str(f+'.json'))
const eq=(a,b)=>assert.deepEqual(a,b)
const vs=Object.values
const sum=a=>a.reduce((x,y)=>x+y,0)
const size=a=>new Set(a).size
const approx=(a,b,t=.00001)=>assert(Math.abs(a-b)<t,`${a} vs ${b}`)
const py=(...args)=>execFileSync('python3',['-B',...args],{cwd:folder,
  encoding:'utf8',maxBuffer:4*1024**2,env:{...process.env,OPENBLAS_NUM_THREADS:'1',OMP_NUM_THREADS:'1'}})

test('single transitions, cumulative fixed pairs and moving-light controls are different samples',()=>{
  const steps=read('surround/readings'), held=vs(steps).flatMap(vs)
  eq(held.length,41)
  eq(held.filter(t=>t.main.passage).length,32)
  const strong=held.filter(t=>t.main.stable)
  eq(strong.length,5)
  for(const t of strong) {
    for(const k of ['smaller','larger','tight','distinct'])eq(t[k].stable,t.main.stable)
    const {limits,stable,emptyMax,cells,n}=t.main
    assert(n>=12&&Math.min(...cells)>=4&&limits.every(a=>a*stable>Math.max(1,emptyMax)))
  }
  const example=read('surround/extended').hat['2'].main.example
  eq(example[0].rgb,example[1].rgb)
  assert(example[0].near>example[1].near&&example[0].moved<example[1].moved)
  const groups=read('surround/trail')
  eq(sum(vs(groups).map(v=>v.frames)),327)
  for(const [id,n,last]of [['hat',104,-10.98871],['duo',208,-2.97164],['flower',87,-.39292]]){
    const t=groups[id],q=t.results.main
    eq(q.n,n)
    eq(sum(t.intervals.map(([a,b])=>b-a+1)),t.frames)
    approx(q.last.at(-1).y,last)
    for(const item of vs(t.results)) {
      assert(item.ok)
      eq(item.steps.length,t.steps.length)
      eq(item.breaks.length,t.steps.length-1)
      for(const [i,step] of item.last.entries())eq(step,item.windows[1+2*i])
      assert(item.last.at(-1).y<0)
    }
  }
  const {summary}=read('ceiling/summary')
  eq([summary['245'].steps,summary['245'].n],[39,260])
  assert(vs(read('lag/lag')).length===5)
})

test('photographic comparisons distinguish finished pairs and uncertain left-right order',()=>{
  const cases=[...read('../light-scenes/japan/pairs'),...read('photo/pairs'),...read('snow/pairs')]
  eq(cases.length,31)
  eq(size(cases.map(s=>s.id)),31)
  const boxes=read('daylight/regions')
  const ok=cases.filter(c=>c.id!=='SN03')
  assert(!boxes.SN03&&ok.every(t=>boxes[t.id]))
  const g=read('daylight/summary').pairs['0.7']['2']
  eq([g.n,g.boxes,g.usable,g.picturesWithTwo,g.bStar.opposite[1]],[30,247,138,28,12])
  eq(sum(ok.map(t=>vs(boxes[t.id]).length)),g.boxes)
  for(const ch of [g.aStar,g.bStar])eq(sum(ch.matrix.flat()),g.usable)
})

test('rehearsals count one vote per source, without counting references as new material',()=>{
  for(const [name,n,ref,answers]of [['fieldtest',297,491,20],['trial',300,495,30]]){
    const p=read(name+'/results')
    eq([p.n,p.all.n,p.all.refs,vs(p.hashes).length],[300,n,ref,answers])
    eq(p.n-sum(vs(p.excluded)),n)
    eq(size(vs(p.hashes)),answers)
    eq(sum(vs(p.figures).flatMap(v=>Object.entries(v).map(([k,w])=>w*Number(k)))),ref)
    eq(vs(p.lots).length,10)
  }
  const s=read('trial/results'),p=read('trial/pictures'),review=read('trial/review')
  eq(review.proposals,s.hashes)
  eq(review.reviews,p.text)
  eq([p.all.n,p.all.agreement.sameSingle,p.all.first.n,p.all.professionalSolo.n],[300,208,29,179])
  for(const [index,method]of p.rows.entries()){
    approx(p.all.source.mean[index][0],s.all[method].pair)
    approx(p.all.source.mean[index][2],s.all[method].overall)
  }
  eq([size(vs(p.forms)),size(vs(p.text))],[20,20])
  eq(sum(vs(p.groups).map(g=>g.agreement.sameSingle)),208)
  eq(sum(vs(p.all.bySize).map(g=>g.singles)),300)
})

test('masked votes and paired-action diagnostic retain units, ties and coverage',()=>{
  const a=read('trial/masked'),d=read('trial/dual')
  eq(size(vs(a.sha)),40)
  eq(d.counts,{'0':142,'1':121,'2':25,'3':12})
  for(const [i,tag]of d.forms.entries()){
    const g=a.overall.conditions[tag]
    approx(sum(g.score),300)
    eq(g.dual.one,242)
    approx(g.dual.onePicked/g.dual.one,d.summary.choice[i])
    eq(g.identical.split??0,0)
  }
  for(const parts of vs(d.byThreshold)){
    eq(sum(vs(parts.references).map(v=>v.n)),d.summary.n)
    eq(sum(vs(parts.sameVisual).map(v=>v.n)),85)
  }
  const p=d.byThreshold['6'].references
  eq([p.closer.n,p.closer.nearer[0][0],p.wider.n,p.wider.nearer[0][0]],[26,19,75,1])
  eq(d.summary.arm.a,118)
})

test('numerical code and vote decoders pass on synthetic inputs without any source files',()=>{
  for(const file of ['trial/test_methods.py','trial/test_more.py','surround/test_tiles.py'])py(file)
})

test('balanced paired displays keep totals and count an agreement only on identical pictures',()=>{
  const v=read('trial/opposite')
  const old=read('trial/pictures')
  eq(old.shaLayout,v.presenter['layout.json'])
  eq(size(vs(v.forms)),20)
  eq(v.all.before.labels,{original:22,reference:121,bothFirst:54,bothLast:3})
  for(const s of [v.all,...vs(v.groups),...vs(v.batches)]){
    const a=s.before,b=s.after
    eq(sum(vs(a.labels)),s.n)
    eq(sum(vs(b.labels)),s.n)
    for(const t of [a,b]){
       const {first,second,original,reference,tie}=t.counts
       eq(first+second+tie,s.n*2)
       eq(original+reference+tie,s.n*2)
       eq(t.consensus.n,(t.labels.original||0)+(t.labels.reference||0))
    }
    for(const [key,row]of Object.entries(s.transitions)){
       eq(sum(vs(row)),a.labels[key]||0)
       eq(sum(vs(s.transitions).map(data=>data[key]||0)),b.labels[key]||0)
    }
    eq(s.allFour.original.n,s.transitions.original.original||0)
    eq(s.allFour.reference.n,s.transitions.reference.reference||0)
    eq(s.allFour.all.n,s.allFour.original.n+s.allFour.reference.n)
  }
  eq(v.all.allFour.all.n,sum(vs(v.batches).map(s=>s.allFour.all.n)))
})

test('the self-contained guide keeps all study modes, links and questions reachable',()=>{
   const content=py('-c','from guide import generate; print(generate())')
   eq(content.match(/<article id="p/g).length,31)
   assert(content.includes("default-src 'none'")&&content.includes('先看光，再定力度'))
   assert(!/<(?:script|iframe|img)[^>]* src=/i.test(content))
   const [script]=content.split('<script>')[1].split('</script>')
   new Script(script)
   const db=JSON.parse(script.split('const db=')[1].split('\n')[0])
   eq([db.quiz.length,db.cases.length,db.city.length],[24,31,28])
   const dirs=read('../../../../phone/meitu-evidence')
   eq(Object.keys(dirs).length,76)
   const links=[...content.matchAll(/data-open="([^"]+)"/g)].map(v=>v[1])
   for(const q of db.quiz) {
      eq(q.length,9)
      assert([0,1,2].includes(q[6])&&q[8]&&q[5])
      links.push(q[7])
   }
   for(const k of links) {
     const [mode,id]=k.split('.')
     assert(['case','book','city','dir','quiz','paste','meter'].includes(mode))
     if(mode==='case')assert(db.cases.some(q=>q.id===id),k)
     if(mode==='book')assert(content.includes('id="p'+id+'"'),k)
     if(mode==='quiz')assert(db.quiz[id],k)
     if(mode==='city')assert(db.city[id],k)
     if(mode==='dir')assert(Object.hasOwn(dirs,id),k)
   }
})
