'use strict'
const test=require('node:test')
const assert=require('node:assert/strict')
const fs=require('node:fs'),path=require('node:path')
const here=path.join(__dirname,'response')
const read=name=>JSON.parse(fs.readFileSync(path.join(here,name+'.json'),'utf8'))
const {build,catalogue,directions,stats,render}=require('./response/catalog.cjs')
const {rows,excluded}=catalogue(),all=build(rows)
const {keys,normalize}=require('../../../phone/meitu.cjs')
const probes=require('./response/sensitivity.cjs')
const {member,classify}=require('./response/membership.cjs')
const triads=require('./response/triads.cjs')
const panels=read('recordings/panels'),results=read('recordings/results')
const order=read('recordings/sequence'),windows=read('recordings/windows')
const steps=Object.values(panels).flatMap(t=>t.steps)
const label=(source,idx)=>'V-'+source+'-'+(idx+1)
const count=(items,f)=>items.reduce((n,t)=>n+f(t),0)
const near=(a,b,e=.02)=>assert(Math.abs(a-b)<=e,a+' vs '+b)
test('main ledger counts an operation once, excludes held-out controls and derivative diagnostics',()=>{
  const s=stats(rows,all)
  const edition=rows.filter(t=>!t.id.startsWith('TP-'))
  const light=stats(edition,build(edition))
  const last=edition.filter(t=>!t.id.startsWith('LS-'))
  const prior=stats(last,build(last))
  const old=last.filter(t=>!['SEA','J','EN','TW'].includes(t.id.split('-')[0]))
  const before=stats(old,build(old))
  const counts=q=>[q.total,q.actions,q.new,q.nonNull,q.indexed,q.newIndexed,q.sources]
  assert.deepEqual(counts(before),[157,152,124,121,139,109,57])
  assert.deepEqual(counts(prior),[173,168,140,137,155,125,68])
  assert.deepEqual(before.isolated,prior.isolated)
  assert.deepEqual(before.untested.filter(t=>!prior.untested.includes(t)),['-HSL-饱和度-红色'])
  assert.deepEqual(counts(light),[180,175,147,144,162,132,74])
  assert.deepEqual(counts(s),[189,184,156,153,170,140,79])
  assert.deepEqual(s.isolated,light.isolated)
  assert.deepEqual(light.untested.filter(t=>!s.untested.includes(t)),['-清晰度','+逆光'])
  assert.deepEqual(s.isolated.filter(t=>!prior.isolated.includes(t)),['+HSL-明度-红色','-HSL-明度-红色'])
  assert.deepEqual(prior.untested.filter(t=>!light.untested.includes(t)),['-HSL-明度-红色'])
  assert.deepEqual(s.byGroup,{S:33,D:18,T:5,A:5,P:34,V:44,F:3,W:6,B:4,K:5,SEA:11,J:1,EN:2,TW:2,LS:7,TP:9})
  assert.deepEqual(prior.byLevel,{direct:24,context:55,mixed:45,null:5,held:41,cut:2,short:1})
  assert.deepEqual(s.byLevel,{direct:26,context:62,mixed:52,null:5,held:41,cut:2,short:1})
  assert.deepEqual(light.byLevel,{direct:26,context:58,mixed:47,null:5,held:41,cut:2,short:1})
  assert.deepEqual(s.byDirection,{'同项截图或停留':34,'相邻有条件':8,'仅拖动':3,'仅混合':4,'待核':27})
  assert.deepEqual(light.byDirection,{'同项截图或停留':34,'相邻有条件':6,'仅目标稀少':1,'仅拖动':3,'仅混合':3,'待核':29})
  assert.deepEqual(prior.byDirection,{'同项截图或停留':32,'相邻有条件':6,'仅目标稀少':1,'仅拖动':3,'仅混合':4,'待核':30})
  assert.equal(directions().length,76)
  assert.equal(keys.length,43)
  assert.equal(stats(rows.filter(r=>r.id.startsWith('S-')),all).sources,27)
  const first=rows.filter(r=>r.id.startsWith('S-')&&r.kind==='direct'&&!r.narrow)
  assert.equal(new Set(first.flatMap(r=>r.tags)).size,13)
  assert.equal(excluded.length,5)
  assert.equal(new Set(rows.map(t=>t.id)).size,rows.length)
  for(const [tag,[grade,...refs]] of Object.entries(all)){
    normalize({[tag.slice(1)]:tag[0]==='-'?-1:1})
    assert.equal(new Set(refs).size,refs.length)
    assert.equal(grade==='待核',refs.length===0)
    for(const ref of refs){
      const row=rows.find(t=>t.id===ref)
      assert(row&&!excluded.includes(ref)&&row.kind!=='null')
      if(!row.tags.includes(tag)){
        const [,id,no]=ref.split('-')
        const step=panels[id].steps[Number(no)-1]
        assert.equal(step.control,tag.slice(1))
        assert(step.path.some(([,v])=>Math.sign(v)===(tag[0]==='-'?-1:1)))
      }
    }
  }
  assert.equal(rows.filter(r=>r.id==='P-markers-5-6').length,1)
  assert.equal(rows.find(r=>r.id==='P-markers-5-6').tags.length,3)
  assert.equal(rows.find(r=>r.id==='P-beach-2-3').kind,'mixed')
  assert(all['+暗部'].includes('V-duo-4')&&all['-亮度'].includes('V-duo-1'))
  assert.equal(all['+氛围'][0],'相邻有条件')
  assert.deepEqual(all['-光感'],['相邻有条件','K-Fde'])
  assert.deepEqual(all['-曝光'],['待核'])
  assert.equal(all['-氛围'][0],'待核')
  assert.equal(all['+色调分离-阴影-蓝色'][0],'仅混合')
  for(const [k,v] of Object.entries(render(rows,all)))
    assert.equal(fs.readFileSync(path.join(here,k),'utf8'),v)
})
test('verified media records and repeated source crops remain distinct from new photographs',()=>{
  const articles=read('articles/mobile-cases')
  const f=articles.cases.flatMap(c=>c.figures)
  assert.equal(f.length,59)
  assert.equal(new Set(f.map(t=>t.sha256)).size,58)
  const docs=['../sliders/sources','autumn/autumn-data','details/sources','texture/sources','portrait/sources','street/sources']
  const images=[...f,...docs.flatMap(p=>Object.values(read(p).files)),...Object.values(read('ambience/sources')),...Object.values(read('fresh/sources'))]
  assert.equal(images.length,186)
  assert.equal(new Set(images.map(t=>t.sha256)).size,181)
  for(const t of images)assert(/^[a-f0-9]{64}$/.test(t.sha256))
  const hashes=JSON.stringify(read('lighting-check/sources')).match(/[0-9a-f]{64}/g)
  assert.equal(hashes.length,13)
  const incoming=[...Object.values(read('sea/sources').files),read('garden/source'),
    ...Object.values(read('colour-check/sources').images),...Object.values(read('drinks/measured').files)].map(t=>t.sha256).concat(hashes)
  assert.equal(incoming.length,74)
  assert.equal(new Set(incoming).size,74)
  assert.equal(new Set(images.map(t=>t.sha256).concat(incoming)).size,255)
  const next=['controls','detail','brightness','tint','rose'].flatMap(dir=>{
    const src=read('../light-scenes/'+dir+'/sources')
    return Array.from(JSON.stringify(src).matchAll(/"sha256":"([a-f0-9]{64})"/g),m=>m[1])
  })
  const extraNotes=fs.readFileSync(path.join(here,'../light-scenes/lighting/notes.md'),'utf8')
  next.push(...extraNotes.match(/[a-f0-9]{64}/g))
  assert.equal(next.length,40)
  assert.equal(new Set(next).size,37)
  assert.equal(new Set(images.map(t=>t.sha256).concat(incoming,next)).size,286)
  const reused=Object.values(read('sea/sources').reused)
  assert.equal(reused.length,3)
  for(const t of reused)assert(images.some(img=>img.sha256===t.sha256))
  const scenes=read('articles/cross').scenes
  assert.deepEqual(scenes.map(({rect:[a,b,c,d]})=>(c-a)*(d-b)),[166380,314622])
  for(const t of scenes)assert(t.rgb_sha256&&t.base.length>1)
  for(const kind of ['details','texture','portrait']){
    const data=read(kind+(kind==='details'?'/measurements':'/observed'))
    const trials=read(kind+'/sources').trials
    const ids=Array.isArray(data)?data.map(t=>t.id):Object.keys(data)
    assert.deepEqual(ids,trials.map(t=>t.id))
  }
  const record=read('ambience/measurements')
  assert.equal(Object.keys(record).length,21)
  for(const r of Object.values(record))assert(r.ncc>.9&&r.blocks.length>=8&&r.n>0)
  near(record['6ce'].delta[3],.25)
  near(record['6ce'].tone['0'].delta[3],8.48)
  near(record['6ce'].tone['220'].delta[3],-9.7)
  const extra=read('lighting/regions').measurements
  assert.equal(extra.length,8)
  assert.equal(count(extra,r=>Object.keys(r.regions).length),40)
  const cup=read('portrait/observed')['cup-sharp'].regions
  assert(cup['发丝'][3][2]>1&&cup['额头小块'][3][2]<0&&cup['额头小块'][4][2]>0)
})
test('matched readings use the same five entry strata and flag sparse or unstable comparisons',()=>{
  const {initialBand,stratify}=require('./response/comparable.cjs')
  assert.deepEqual([0,54.9,55,109,110,164,165,219.99,220,255].map(initialBand),[0,0,1,1,2,2,3,3,4,4])
  assert.throws(()=>initialBand(256))
  const make=v=>({w:96,h:120,data:Buffer.alloc(96*120*3,v),y:Float32Array.from({length:96*120},()=>v)})
  const q=stratify(make(55),make(175),{shift:[0,0],box:[0,0,96,120],omit:[]},true)
  assert.deepEqual(q[1][2],[55,120,0,0,0,0])
  assert.equal(q[3][2],null)
  const baseline=read('comparable')
  assert.deepEqual(Object.keys(baseline),read('../sliders/sources').trials.map(x=>x.id))
  for(const {all,flat} of Object.values(baseline)){
    assert.equal(all.length,5);assert.equal(flat.length,5)
    for(const [j,r] of flat.entries())assert(r[0]<=all[j][0]&&r[1]<=all[j][1])
    for(const row of [all,flat])for(const [i,[n,c,a]] of row.entries()){
      if(n<200||c<8)assert.equal(a,null)
      else assert(a.length===6&&a[0]>=55*i&&a[0]<=Math.min(55*(i+1),255)&&a[5]>=0&&a.every(Number.isFinite))
    }
  }
  const {court,dusk,curtain,neon}=baseline
  near(court.all[1][2][1],83.1)
  near(dusk.all[1][2][1],80.38)
  near(curtain.all[2][2][1],-28.89)
  near(curtain.flat[4][2][1],-.33)
  assert.equal(neon.flat[3][2],null)
  assert(neon.all[3][2][5]>20)
  const hat=read('recordings/levels').hat.find(t=>t.index===3&&t.kind==='end')
  assert.equal(hat.value,-100)
  near(hat.groups[2][2][1],-19.65)
})
test('Thai panels keep exposure separate from light sensitivity and do not inflate evidence for a single control',()=>{
  const s=read('fresh/sources'),p=read('fresh/ui-readings'),rec=read('fresh/measurements'),qa=read('fresh/hsl-qa')
  assert.equal(Object.keys(s).length,5)
  assert.equal(Object.keys(rec).length,17)
  assert.equal(p.Fe.value,-30)
  assert.notDeepEqual(p.Fe.exposure_at,p.Fe.selected_at)
  assert.equal(p.Fg.value,0)
  assert.equal(p.Fi.saturation,40)
  assert.equal(p.Fh.saturation,40)
  assert.equal(p.cn_glow.sha256,read('../sliders/sources').files['glowP2.png'].sha256)
  for(const [k,r] of Object.entries(rec)){
    assert(r.ncc>.95&&r.blocks.length>=16&&r.shift_med90max[1]<.5)
    near(r.delta[0]*.2126+r.delta[1]*.7152+r.delta[2]*.0722,r.delta[3])
    assert(Math.abs(r.raw_delta[0]-r.delta[0])<.35)
    for(const [zone,v] of Object.entries(qa[k]||{}))near(v.dS_mean,r.hsl_derived.roi[zone].dS,.00001)
  }
  assert.deepEqual(rows.filter(r=>r.id.startsWith('K-')).map(t=>[t.id,t.kind,t.tags[0]]),
    ['+亮度','-光感','+氛围','+HSL-饱和度-绿色','+HSL-饱和度-蓝色'].map((t,i)=>['K-F'+['cd','de','ef','gh','hi'][i],'context',t]))
  near(rec.Fcd.delta[3],11.32)
  near(rec.Fde.roi.cheek.delta[3],-9.81)
  near(rec.Fef.roi.hair.delta[3],13.05)
  near(rec.Fcf.delta[3],8.59)
  near(rec.Fcf.roi.cheek.delta[3],-4.19)
  near(rec.Ffg.delta[3],.001)
  near(rec.Fgh.hsl_derived.roi.grass.dS,7.12)
  near(rec.Fhi.hsl_derived.roi.sky.dS,11.34)
})
test('recording identity, timing, displacement and step-to-step changes',()=>{
  assert.equal(steps.length,44)
  assert.equal(count(steps,r=>r.path.length),333)
  assert.equal(count(Object.values(panels),v=>v.checks.length),49)
  assert.equal(new Set(Object.values(panels).map(p=>p.videoSha256)).size,5)
  let unique=0,handovers=0
  for(const [k,x] of Object.entries(panels)){
    const seen=new Set(x.checks.flatMap(t=>t.slice(0,2)))
    assert(/^[a-f0-9]{64}$/.test(x.videoSha256))
    assert.equal(x.steps.length,results[k].steps.length)
    assert.equal(x.steps.length,order[k].sequence.length)
    for(const [index,t] of x.steps.entries()){
      const id=label(k,index),r=results[k].steps[index],s=order[k].sequence[index]
      const [start,end]=[t.path[0][0],t.path.at(-1)[0]]
      assert(rows.find(a=>a.id===id))
      assert.equal(t.control,r.control)
      assert.equal(t.control,s.control)
      assert.deepEqual(r.frames,[start,end])
      assert.deepEqual(r.frames,s.at)
      assert.deepEqual(r.path.map(v=>[v[0],v[2]]),t.path)
      for(const n of [...t.path.map(v=>v[0]),...t.startSamples,...t.endSamples,...(t.windows||[]).flatMap(p=>p[1])]){
        assert(n>=0&&n<x.frameCount);seen.add(n)
      }
      assert(t.startSamples.includes(start)&&t.endSamples.includes(end))
      assert.equal(t.path[0][1],0)
      assert.equal(t.lastReading==='held',new Set(t.endSamples).size>=3&&(Math.max(...t.endSamples)-Math.min(...t.endSamples))*5>=x.fps)
      assert.deepEqual(s.match.slice(0,2),[0,0])
      assert(s.match[2]>.92&&s.match[2]>s.match[3])
      for(const [j,z] of order[k].regions.entries()){
        const d=r.change[z]
        near(d[0]*.2126+d[1]*.7152+d[2]*.0722,d[3])
        near(d[3],s.delta[j][0])
        if(s.handover){
          const g=s.handover
          assert.deepEqual(g.match.slice(0,2),[0,0])
          assert(g.match[2]>g.match[3]&&Math.abs(g.delta[j][0])<=.92)
          const after=order[k].sequence[index+1].before[j]
          s.before[j].forEach((v,c)=>near(v+s.delta[j][c]+g.delta[j][c],after[c],.021))
        }
      }
      if(s.handover)handovers++
    }
    unique+=seen.size
  }
  assert.equal(unique,494)
  assert.equal(handovers,39)
})

test('multiple strength observations de-duplicate both the final windows and same-value revisits',()=>{
  const measurements=read('recordings/window-results')
  const entries=new Map(),controls=new Set()
  let end=0,mid=0
  assert.equal(windows.length,23)
  for(const [k,clip] of Object.entries(panels)){
    const group=windows.filter(v=>v.key===k)
    const got=measurements[k]
    assert.equal(got.length,group.length)
    for(const [i,t] of group.entries()){
      assert.equal(t.control,clip.steps[t.step-1].control)
      assert((t.last-t.first)*5>=clip.fps)
      assert.equal(got[i].value,t.value)
      assert.deepEqual(got[i].interval,[t.first,t.last])
      for(const data of Object.values(got[i].regions))for(const [m,lo,hi,last] of data)
        assert(lo<=m&&m<=hi&&lo<=last&&last<=hi)
    }
    for(const [idx,s] of clip.steps.entries()){
      const vals=[]
      if(s.lastReading==='held'){vals.push(s.path.at(-1)[1]);end++}
      for(const [v] of s.windows||[]){vals.push(v);mid++}
      for(const t of group.filter(x=>x.step===idx+1)){
        if(s.endSamples.some(n=>n>=t.first&&n<=t.last))continue
        vals.push(t.value)
        mid++
      }
      if(vals.length)entries.set(label(k,idx),new Set(vals))
      if(new Set(vals).size>1)controls.add(s.control)
      assert(!vals.includes(0))
    }
  }
  assert.deepEqual([end,mid,entries.size,count([...entries.values()],x=>x.size),[...entries.values()].filter(x=>x.size>1).length,controls.size],[41,27,42,67,16,10])
  const all=Object.values(read('recordings/levels')).flat()
  assert.equal(all.length,52)
  for(const row of all){
    assert([3,4].includes(row.samples.length)&&row.groups.length===5)
    for(const [n,c,d] of row.groups){
      if(n<200||c<8)assert.equal(d,null)
      else assert(d.length===12&&d.every(Number.isFinite)&&d.slice(5,9).every(x=>x>=0)&&d[9]<=d[10]&&d[10]<=d[11])
    }
  }
  const hues=read('recordings/hue-bands')
  assert.equal(count(Object.values(hues),v=>v.steps.length),14)
  const yellow=hues.blossom.steps.find(s=>s.control==='HSL-饱和度-黄色')
  const follow=yellow.flow.find(x=>x[0]===60&&x[1]===30)
  assert.equal(follow[2],671)
  assert(follow[5][0]>25&&follow[6][0]<-60)
})
test('comparison against the pre-existing model uses the same inputs and does not count as new examples',()=>{
  const observations=read('recordings/residuals')
  const list=Object.values(observations).flat()
  assert.equal(list.length,35)
  const items=list.flatMap(t=>Object.values(t.regions))
  assert.equal(items.length,237)
  for(const [k,entries] of Object.entries(observations))for(const trial of entries){
    const row=order[k].sequence.find(s=>s.control===trial.control&&s.at[0]===trial.frames[0])
    assert.deepEqual(trial.frames,row.at)
    assert.equal(panels[k].steps.find(t=>t.path[0][0]===row.at[0]).lastReading,'held')
    order[k].regions.forEach((q,j)=>{
      const values=trial.regions[q]
      assert.equal(values.length,4)
      values[0].forEach((v,i)=>near(v,row.delta[j][i]))
    })
  }
  const gaps=[0,1,2,3].map(i=>items.filter(t=>{
    const [actual,...pred]=t.map(r=>r[i])
    return actual<Math.min(...pred)-2||actual>Math.max(...pred)+2
  }).length)
  assert.deepEqual(gaps,[52,78,83,45])
  const misses=items.filter(t=>Math.abs(t[0][0])>2&&t.slice(1).every(v=>Math.abs(v[0])<=1))
  assert.equal(misses.length,27)
})
test('the sparse model tests do not impersonate texture, spatial or unsupported fields',()=>{
  const a=read('strengths'),b=read('joint'),c=read('triads')
  assert.deepEqual(a.conditions.map(t=>[t.name,t.sign]),probes.single)
  assert.deepEqual(b.conditions.map(t=>[t.a,t.b,t.x,t.y]),probes.couples.map(([a,b,x=1,y=1])=>[a,b,x,y]))
  assert.deepEqual(c.conditions.map(t=>t.names),triads.triads)
  assert.equal(count(a.pools,p=>p[1]),900)
  assert.equal(a.pools.length,14)
  assert.equal(c.samples,900)
  assert.deepEqual(a.pools,b.pools)
  assert.deepEqual([a.conditions.length,b.conditions.length,c.conditions.length],[69,37,10])
  assert.equal(new Set(probes.single.map(x=>x[0])).size,38)
  for(const doc of [a,b,c]){
    assert.deepEqual(doc.levels,[10,30,60])
    assert.deepEqual(doc.profiles,['mild','base','strong'])
    for(const t of doc.conditions){
      if(doc!==c){
        assert.equal(t.mid.length,14)
        assert.equal(t.all.length,3)
        assert(t.all.every(profile=>profile.length===(doc===b?9:3)))
        for(const data of [...t.all.flat(),...t.mid])assert(data.length===(doc===b?12:9)&&data.every(Number.isFinite))
      }else{
        assert.equal(t.stats.length,3)
        for(const [s,counts,p90] of t.stats.flat()){
          assert.equal(s.length,2);assert.equal(s[0].length,9)
          assert(counts.length===3&&counts.every(n=>n>=0&&n<=900))
          assert(p90[0][1]>=s[0][1])
        }
      }
    }
  }
  const zero=Buffer.alloc(441,0),one=Buffer.alloc(441,1),two=Buffer.alloc(441,2),three=Buffer.alloc(441,3)
  assert.deepEqual(probes.paired(zero,one,two,three)[0],[0,0,3,3,0,0,1,3])
  assert.deepEqual(probes.paired(zero,one,two,one)[0],[2,2,1,1,-2,-2,-1,1])
  const states=[zero,one,one,two,one,two,two,three]
  assert.deepEqual(triads.region(states,0,147),[0,0,3,1,1,1,1,1,1])
  states[7]=Buffer.alloc(441,5)
  assert.deepEqual(triads.region(states,0,147),[2,2,5,3,3,3,1,1,1])
})
test('colour occurrence is determined on the starting frame with the comparison region held apart',()=>{
  assert(!member(10,10,10,0)&&!member(23,0,0,0)&&member(24,0,0,0))
  assert(member(255,0,3,0)&&member(255,3,0,0))
  assert(member(0,255,255,180)&&!member(0,255,255,240))
  assert(member(0,0,255,240)&&!member(0,0,255,275))
  const v=Buffer.alloc(4*441)
  function add(row,region,n=5){for(let i=0;i<n;i++)v[row*441+region*147+i*3]=128}
  add(0,0);add(1,2);add(2,0);add(2,2);add(3,1,48);add(3,0,4)
  assert.deepEqual(classify(v,0),[[0],[1],[2],[3]])
  const grid=read('membership')
  assert.equal(grid.channels.length,7)
  for(const channel of grid.channels){
    assert.equal(channel.n.reduce((a,b)=>a+b),900)
    for(const sets of channel.profiles.flat())sets.forEach((t,i)=>{
      if(channel.n[i])assert(t.length===6&&t.every(Number.isFinite))
      else assert.equal(t,null)
    })
  }
})
