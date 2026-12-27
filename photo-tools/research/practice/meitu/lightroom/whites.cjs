'use strict'
// Follow-up on clipping. This does not change the initial study or its settings.
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path')
const {frame}=require('../../../../phone/meitu-device.cjs')
const {patches,readPatches,specs,load}=require('./chart.cjs')
const requests=require('./whites-requests.json'),original=load()
const p=n=>path.join(__dirname,n)
const sha=b=>require('node:crypto').createHash('sha256').update(b).digest('hex')
const groups=[
   ['stop','high','oneHigh','stopFirst','highFirst'],
   ['slightExp','slightHigh','slightBoth','slightExpFirst','slightHighFirst']
]
function confirm(){
 const steps={...Object.fromEntries(Object.entries(specs).map(([k,options])=>[k,{source:'chart',options}])),...requests}
 for(const [a,b,c,d,e]of groups){
   const lens=steps[a].options,high=steps[b].options
   assert.deepEqual(Object.keys(lens),['exposure'])
   assert.deepEqual(Object.keys(high),['highlights'])
   assert.equal(steps[a].source,'chart')
   assert.equal(steps[b].source,'chart')
   assert.deepEqual(steps[c],{source:'chart',options:{...lens,...high}})
   assert.deepEqual(steps[d],{source:a,options:high})
   assert.deepEqual(steps[e],{source:b,options:lens})
 }
 assert.equal(Object.keys(requests).length,8)
 return steps
}
async function extract(dir){
 const all={...original},out={}
 for(const [key,{source}] of Object.entries(requests)){
    const f=path.join(dir,key+'.png')
    const st=fs.lstatSync(f)
    assert(st.isFile()&&st.size<6000000)
    const {record,rgb}=await frame(fs.readFileSync(f),'png',null)
    assert(record.rgbSHA256===sha(rgb))
    const item={inputSHA:all[source].record.rgbSHA256,record,rows:readPatches(rgb)}
    out[key]=item
    all[key]=item
 }
 return out
}
function validate(data){
 const all={...original,...data}
 assert.deepEqual(Object.keys(data),Object.keys(requests))
 for(const [k,r]of Object.entries(data)){
    const c=r.record
    assert.equal(r.inputSHA,all[requests[k].source].record.rgbSHA256)
    assert.equal(r.rows.length,72)
    assert.equal(c.encoding.iccSHA256,original.chart.record.encoding.iccSHA256)
    assert.equal(c.encoding.format,'png')
    assert.equal(c.alignment.marks,35)
    assert(c.alignment.weakestJump>=48)
    assert.equal(c.orientation??1,1)
    assert.deepEqual([c.width,c.height],[896,512])
    for(const name of ['rgbSHA256','fileSHA256'])assert.match(c[name],/^[a-f0-9]{64}$/)
    for(const [s,lo,hi]of r.rows){
       for(const t of [s,lo,hi])assert.equal(t.length,3)
       assert(s.every((v,i)=>Number.isInteger(v)&&Number.isInteger(lo[i])&&Number.isInteger(hi[i])&&
         lo[i]>=0&&lo[i]*1024<=v&&v<=hi[i]*1024&&hi[i]<=255))
    }
 }
 return all
}
function measure(item){
 const grey=item.rows.slice(0,36)
 const mean=grey.map(([s])=>s.reduce((u,v)=>u+v,0)/3072)
 const clipped=grey.map(([s,lo])=>lo.every(n=>n===255))
 const color=item.rows.slice(36)
 const first=clipped.indexOf(true)
 assert(first>=0&&clipped.slice(first).every(Boolean))
 return {
    grey:mean.map(v=>Math.round(v*1000)/1000),from:patches[first].rgb[0],total:36-first,
    colors:color.filter(([s,lo])=>lo.some(n=>n===255)).length,
    rgb:item.record.rgbSHA256
 }
}
function study(){
 const b=fs.readFileSync(p('whites-data.json'))
 assert.equal(sha(b),'0e9d22087909fcae3d7134c9d09e3e182dfaf35f2ef4a44649947d107fae5832')
 const all=validate(JSON.parse(b)),steps=confirm()
 const keys=['chart',...groups.flat()]
 const q=Object.fromEntries(keys.map(k=>[k,measure(all[k])]))
 return {samples:patches.slice(0,36).map(p=>p.rgb[0]),series:q,groups,values:groups.map(([a,b])=>[steps[a].options.exposure,steps[b].options.highlights])}
}
function originalAudit(dir){
 return require('./chart.cjs').extract(dir).then(data=>assert.deepEqual(data,original))
}
module.exports={confirm,validate,measure,study,extract,originalAudit}
function markdown(d){
 const out=['# 哪些亮面还能分开','',
   '[初测](chart.md) · [追加请求及输入顺序](whites-requests.json) · [测量值](whites-data.json) · [重算](whites.cjs) · [离线读本](study.html)','',
   '看到初测中曝光 +1 与六项组合有多块浅灰合为纯白后，追加八次 Adobe 连接器调用，只检查曝光和高光。共 19 次实际输出，18 种非零调整请求，另有一次零调整。每次在自制灰阶和色块上操作，没有提交任何摄影作品。第一次实验的匹配值、模拟、样本和盲评均未因后测改变。','',
   '两组使用同一色卡。一组刻意加到一档，另一组略加曝光用于检查较小剂量。表头中的数字是输入灰阶，列值取输出中心 32 × 32 个像素三个通道的平均。纯白要求中心所有通道的所有像素都等于 255。色块触顶是 36 块彩色中至少有一个通道在整个中心都等于 255 的块数。它不直接等于色彩损失，有些已经达到极值的通道后来会降下来。','']
 for(const [i,keys] of d.groups.entries()){
    const [a,b]=d.values[i],index=[128,176,192,200,224,240,248,251].map(g=>d.samples.indexOf(g))
    assert(index.every(n=>n>=0))
    const names=['原始输入','只加曝光','只压高光','同次提交','先曝光再压高光','先压高光再曝光']
    out.push('## 曝光 +'+a+'，高光 '+b,'',
       '| 做法 | 128 | 176 | 192 | 200 | 224 | 240 | 248 | 251 | 纯白从 | 纯白格数 | 色块触顶 |',
       '| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |')
    for(const [j,key]of ['chart',...keys].entries()){
        const r=d.series[key]
        out.push('| '+[names[j],...index.map(n=>r.grey[n].toFixed(1)),r.from,r.total,r.colors].join(' | ')+' |')
    }
    const [,,x,y,z]=keys.map(k=>d.series[k])
    assert.equal(x.rgb,y.rgb)
    assert.notEqual(x.rgb,z.rgb)
    out.push('',i===0?'先压高光后加曝光，只比同次提交多留一格接近白的浅灰。与此同时，有 24 块彩色出现整块某个通道触顶。不能仅因多分开一格灰就判定调色更好。':
     '小幅提亮时，中灰被稍稍打开，192 这块浅灰反而略低。原本 248 和 251 的灰块在同次操作中都变为 255，二者原先的区别消失。若这就是白衣上最要紧的一点差别，先检查曝光或输入能不能换，别指望末端的压光一定能救回它。','')
 }
 out.push('## 如何解释顺序','',
   '同次提交只调用一次。两步实验则从第一步实际返回的 8 位 PNG 重新开始。两种强度里，同次提交与先加曝光再压高光的整图解码 RGB 摘要都相同，和先压高光再加曝光都不相同。比较的是像素，文件头和压缩字节不必一致。','',
   '两步操作会重新编码和量化。不能据此判断手机滑杆拖动先后，或 Lightroom、Camera Raw 里非破坏式显影设置的顺序。这里的观察也不能代替人脸或衣料纹理。','',
   '给照片定稿时，选一对真的需要分开的亮面，例如屏幕底色与白字、高光旁的一道衣褶。让中间受光面达到预期后，就回去看这对亮面。两处同时发白，优先从同一原片收回使两者合并的操作。若整幅光量已经对了，单独检查压高光会不会连灯带的光泽也抹掉。','')
 return out.join('\n')
}
module.exports.markdown=markdown
if(require.main===module)(async()=>{
    const [dir,flag,...rest]=process.argv.slice(2)
    assert(!rest.length&&(!flag||flag==='--record'))
    const data=study()
    if(dir){
       await originalAudit(dir)
       assert.deepEqual(await extract(dir),JSON.parse(fs.readFileSync(p('whites-data.json'))))
    }
    const file=p('whites.md'),doc=markdown(data)
    if(flag&&!fs.existsSync(file))fs.writeFileSync(file,doc,{flag:'wx'})
    assert.equal(fs.readFileSync(file,'utf8'),doc)
    console.log('Two independent exposure/highlight checks',dir?'all 19 PNG outputs decoded':'stored readings',data.groups.length)
})().catch(err=>{console.error(err);process.exitCode=1})
