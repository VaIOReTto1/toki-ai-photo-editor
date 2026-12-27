'use strict'
const test=require('node:test'),assert=require('node:assert/strict')
const {inspect,levels,concise}=require('./meitu-meter.cjs')
const {parse,format}=require('./meitu.cjs')
test('all-neutral controls reproduce every measured patch, independent of the response profile',()=>{
 const out=inspect(parse(format({})))
 for(const p of Object.values(out.peeks))assert.deepEqual(p.samples.map(r=>r.y),levels)
 assert.equal(Object.keys(out.individual).length,0)
})
test('stacked lift persists even when highlight adjustment is negative, grouped ablations are not arithmetic sums',()=>{
 const q={曝光:8,暗部:27,高光:-32,逆光:15,自然光:11,智能补光:17}
 const d=inspect(q)
 const i=levels.indexOf(64)
 assert(d.peeks.base.samples[i].y>100)
 assert(d.without.allAssist[i]>0&&d.without.shade[i]>0)
 assert.equal(d.without.high[i],0)
 assert(d.peeks.strong.samples[i].y>d.peeks.mild.samples[i].y)
 assert.notDeepEqual(d.without.allAssist,levels.map((_,k)=>d.individual.逆光[k]+d.individual.自然光[k]+d.individual.智能补光[k]))
 assert.match(concise(d),/未连接美图/)
})
test('a neutral strip flags unmeasured effects and reports colour split even at fixed luminance',()=>{
 const z=inspect({'色调分离-高光-黄色':17,'HSL-饱和度-橙色':-19,暗角:8,锐化:9,颗粒:7})
 assert.equal(z.excluded.length,4)
 const {rgb:[r,g,b]}=z.peeks.base.samples[levels.indexOf(192)]
 assert(r>b&&g>b)
 assert.equal(z.peeks.base.samples[0].y,levels[0])
 assert.throws(()=>inspect({'智能选区':23}))
})
