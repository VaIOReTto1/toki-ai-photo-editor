'use strict'
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path')
const {load,centers,specs,patches}=require('./chart.cjs')
const {preview,profiles}=require('../../../../phone/meitu-preview.cjs')
const {normalize,format,parse}=require('../../../../phone/meitu.cjs')
// Pick one known patch for each control. Numbers used in a local sensitivity test, never a prescription.
const targets=[
 ['stop','exposure','曝光','N128'],['dark','shadows','暗部','N64'],
 ['high','highlights','高光','N192'],['curve','contrast','对比度','N192'],
 ['red','channelSaturation','HSL-饱和度-红色','MH0'],['sat','saturation','饱和度','MH180']
]
const anchors=new Set(targets.map(t=>t[3]))
const data=Buffer.from(patches.flatMap(v=>v.rgb))
const delta=(x,y)=>x.reduce((v,a,k)=>v+Math.abs(a-y[k]),0)/3
const round=v=>Math.round(1000*v)/1000
const integer=v=>Math.sign(v)*Math.min(100,Math.round(Math.abs(v)))||0
function predict(q,level){
 const r=preview(data,{width:72,height:1,channels:3},q,level)
 return patches.map((_,i)=>[...r.subarray(3*i,3*i+3)])
}
function align(rows,level){
 const out={}
 for(const [id,k,target,name]of targets){
   const idx=patches.findIndex(p=>p.id===name)
   assert(idx>=0)
   const ref=centers(rows,id)[idx]
   const step=specs[id][k]
   const tested=Array.from({length:201},(_,j)=>{
      const v=j-100,score=delta(predict({[target]:v},level)[idx],ref)
      return {v,score}
   })
   tested.sort((x,y)=>x.score-y.score||Math.abs(x.v)-Math.abs(y.v)||x.v-y.v)
   const nearest=tested[0]
   out[k]={id,target,name,step,value:nearest.v,cost:round(nearest.score),
           ties:tested.filter(t=>t.score===nearest.score).length}
 }
 return out
}
const simple=(values,correction,useFit)=>Object.fromEntries(Object.entries(correction)
  .filter(([k])=>Object.hasOwn(values,k)).map(([k,v])=>[v.target,integer(values[k]*(useFit?v.value/v.step:1))]))
function tests(rows,level){
 const correction=align(rows,level)
 const results={}
 for(const [id,values]of Object.entries(specs)){
   if(id==='unchanged')continue
   const expected=centers(rows,id)
   const choose=(fit)=>{
     const settings=simple(values,correction,fit)
     assert.deepEqual(parse(format(settings)),normalize(settings))
     const pred=predict(settings,level)
     const errors=patches.flatMap((p,i)=>anchors.has(p.id)?[]:[delta(pred[i],expected[i])])
     assert.equal(errors.length,67)
     const avg=v=>round(v.reduce((s,e)=>s+e,0)/v.length)
     const sorted=[...errors].sort((a,b)=>a-b)
     return {settings,mae:avg(errors),grey:avg(errors.slice(0,33)),colour:avg(errors.slice(33)),
        p95:round(sorted[Math.ceil(.95*sorted.length)-1]),max:round(sorted.at(-1))}
   }
   results[id]={copy:choose(false),adjusted:choose(true)}
 }
 return {correction,results}
}
const index=n=>patches.findIndex(q=>q.id===n)
const ids=['N64','N128','N192']
function report(rows,stats){
 const {results,correction}=stats.base
 const controls=Object.values(correction)
 const names={stop:'曝光 +1',dark:'阴影 +19',high:'高光 −27',curve:'对比度 +20',sat:'饱和度 +15',red:'红色饱和度 −21',stopB:'曝光 +0.5',down:'曝光 −1',together:'组合一',subtle:'组合二'}
 const lines=['# 一个数值能否跨软件沿用','',
 '[题组约定](protocol.md) · [Adobe 请求值](chart-requests.json) · [读数](chart-data.json) · [近似计算](chart-results.json)','',
 '用[现成色卡](../../../../phone/meitu-device.cjs)独立向 Adobe 连接器提交 11 组值，输出 PNG，未使用个人照片。每次用同一张原始 RGB 输入。零调整的 RGB 与原图逐字节相同，12 张都通过 35 处双轴定位检查，尺寸为 896 × 512、内嵌色彩配置一致。色卡含 36 个中性阶和三种明暗各 12 个色相，取每格中心 32 × 32 的三通道平均。','',
 '这里能实测的是 Adobe 连接器。美图列采用[现有数值近似](../../../../phone/meitu-preview.cjs)。没有操作 Lightroom 桌面端或美图手机端，不能从中得出实机换算值。','',
 '## 灰阶上的同名操作','',
 '下表按 R、G、B 三个通道的算术平均读数，单位为 8 位编码级。每行只改一项。原本 192 的浅灰变成 255 时，无法再和更亮的白块分开。','',
 '| 项目 | Adobe 64 | 128 | 192 | 模拟照写 64 | 128 | 192 |',
 '| --- | ---: | ---: | ---: | ---: | ---: | ---: |']
 const neutral=v=>ids.map(t=>(v[index(t)].reduce((x,y)=>x+y,0)/3).toFixed(1)).join(' | ')
 for(const id of ['stop','down','curve','high','dark']){
   lines.push('| '+names[id]+' | '+neutral(centers(rows,id))+' | '+neutral(predict(results[id].copy.settings,'base'))+' |')
 }
 lines.push('','## 匹配一块后，其他色块怎么办','',
 '每项拿下表一块试验。在允许范围内找到该通道平均绝对误差最小的整数，并列时优先绝对值小的，再取较小值。同一项改动幅度时按比例取整，半格向远离零的一侧取整。三种假设各自匹配。下表为研究参数，不能直接用在手机上。','',
 '| 实测输入 | 参照色块 | 对照项 | 较弱模型 | 基准模型 | 较强模型 | 基准并列数 |','| --- | --- | --- | ---: | ---: | ---: | ---: |')
 for(const [index,c] of controls.entries()){
   const k=targets[index][1]
   lines.push('| '+[names[c.id],c.name,c.target,...Object.keys(profiles).map(p=>stats[p].correction[k].value),c.ties].join(' | ')+' |')
 }
 lines.push('','计算误差时，所有情况一律去掉这五个参照块。下表每行另 67 块等权，包括 33 块中性灰与 34 块彩色。每块先计算三个通道和 Adobe 读数绝对差的平均值，再对块求平均。末列为修正后第 95 百分位，按从小到大向上取位。显色差多少和照片好不好看须分开判断。','',
 '| 操作 | 照写 | 单点后 | 照写灰阶 | 单点后灰阶 | 照写彩色 | 单点后彩色 | 单点后 P95 |',
 '| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |')
 for(const id of ['stop','dark','high','curve','red','sat','stopB','down','together','subtle']){
   const {copy:a,adjusted:b}=results[id]
   lines.push('| '+[names[id],a.mae,b.mae,a.grey,b.grey,a.colour,b.colour,b.p95].join(' | ')+' |')
 }
 lines.push('','前六行的参照块曾用于匹配。曝光半档、负一档和两组组合没有用自身任何色块来定值。组合一同时使用前六项，组合二为曝光 +0.25、对比度 +10、阴影 +10、高光 −13、饱和度 +8。美图近似只接受整数，照写时 +0.25 会变为 0。组合比较也包含取整的影响。','',
 '对操作少的图，优先想清楚欠的是整幅通光量、受光面的过渡还是物体之间的色差。遇到亮字、雪面或白衣，别只求中灰接近。监看原先已经很亮的一阶是否还分得开。色卡没有纹理、皮肤与空间光照，不能作审美证据。','')
 return lines.join('\n')
}
function run(record=false){
 const rows=load()
 const stats=Object.fromEntries(Object.keys(profiles).map(p=>[p,tests(rows,p)]))
 for(const [name,content]of [['chart-results.json',JSON.stringify(stats,null,2)+'\n'],['chart.md',report(rows,stats)]]){
    const f=path.join(__dirname,name)
    if(record&&!fs.existsSync(f))fs.writeFileSync(f,content,{flag:'wx'})
    assert.equal(fs.readFileSync(f,'utf8'),content)
 }
 return stats
}
module.exports={targets,align,integer,simple,predict,tests,run}
if(require.main===module){run(process.argv[2]==='--record');console.log('Checked three proxy profiles against the same Adobe chart responses')}
