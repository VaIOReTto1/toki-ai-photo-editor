'use strict'
// Direct Adobe connector diagnostic using only measured values.
// No fitting, no comparison photos, no Lightroom or Meitu assumptions.
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path')
const {patches,load,specs,centers}=require('./chart.cjs')
const singles=['stop','dark','high','curve','sat','red']
const clip=x=>Math.max(0,Math.min(255,x))
const mean=q=>q.reduce((a,b)=>a+b,0)/q.length
const fmt=x=>x.toFixed(2)
const show=a=>a.map(v=>v.toFixed(1)).join(' / ')
function read(){
 const rows=load()
 const keys=singles.flatMap(t=>Object.keys(specs[t]))
 assert.equal(keys.length,new Set(keys).size)
 assert.deepEqual(specs.together,Object.assign({},...singles.map(t=>specs[t])))
 const data=Object.fromEntries(['unchanged',...singles,'together'].map(t=>[t,centers(rows,t)]))
 const clean=(t,i,k)=>rows[t].rows[i][1][k]>=1&&rows[t].rows[i][2][k]<=254
 return patches.map((p,i)=>{
   const x=data.unchanged[i],actual=data.together[i]
   assert.deepEqual(x,p.rgb)
   const sum=x.map((a,k)=>a+singles.reduce((s,t)=>s+data[t][i][k]-a,0))
   const diff=actual.map((v,k)=>Math.abs(v-clip(sum[k])))
   const inside=sum.every((v,k)=>v>=1&&v<=254&&Object.keys(data).every(t=>clean(t,i,k)))
   return {id:p.id,x,actual,added:sum.map(clip),diff,inside}
 })
}
function report(rows){
 const parts=[['全部',rows],['中性灰',rows.slice(0,36)],['彩色',rows.slice(36)],['中心未触顶或触底',rows.filter(r=>r.inside)]]
 const out=['# 同一软件里，六项一起调会发生什么','','[色卡实测](chart.md) · [请求值](chart-requests.json) · [原始读数](chart-data.json) · [复核代码](stack.cjs)','',
 '这是在读过色卡后补做的解释，只使用 Adobe 连接器保存的读数。六项分别单调一次，再在同一原始输入上同时调整这六项。曝光 +1、阴影 +19、高光 −27、对比度 +20、饱和度 +15、红色饱和度 −21。每次都从原图开始。没有重复导入、串联导出或拟合曲线。','',
 '如果把每项单独造成的 RGB 变化加起来，叠到原始读数上，再限制在 0 到 255 之间，是否等于一起调的读数？比较每块中心的三个通道均值。最后一行更严格，要求所有八个输入与输出在该格的 32 × 32 中心内均没有触及 0 或 255，相加预测也在 1 到 254 之间。即使通过，也无法断定内部计算没有发生限幅。','',
 '| 范围 | 色块 | 平均通道绝对差 | 任一通道差超过 4 的色块 | 最大通道差 |','| --- | ---: | ---: | ---: | ---: |']
 for(const [name,set]of parts){
   const delta=set.flatMap(z=>z.diff)
   assert(delta.length)
   out.push('| '+[name,set.length,fmt(mean(delta)),set.filter(r=>Math.max(...r.diff)>4).length,fmt(Math.max(...delta))].join(' | ')+' |')
 }
 out.push('','下表固定深灰、中灰、浅灰、红与青，再补一块严格子集中差异最大者。色块与位置固定，差值只反映这次设置和编码。4 级用来帮助浏览，未作视觉可察觉阈值。','',
 '| 色块 | 输入 RGB | 单独变化相加后 | 实际同时调 | 严格通过 |','| --- | --- | --- | --- | --- |')
 const first=parts.at(-1)[1].slice().sort((a,b)=>Math.max(...b.diff)-Math.max(...a.diff))[0]
 for(const id of new Set(['N64','N128','N192','MH0','MH180',first.id])){
   const q=rows.find(t=>t.id===id)
   out.push('| '+[id,show(q.x),show(q.added),show(q.actual),q.inside?'是':'否'].join(' | ')+' |')
 }
 out.push('','实际看片时，单项的作用只能作为线索。曝光变动会改变需要保护的亮度区间，饱和度和单色控制也会在同一色块上相遇。先看完整方案下最亮的有色物能否分层，再从完整设置暂时撤掉一组看得失。给美图的最终文字仍然一次导入。','',
 '这里仅能检验“把单项的像素差相加”这一假设。量化、色调曲线、区域选择和色域边界都可能导致偏差。没有推断应用内部执行次序，不能从本项推出 Lightroom 或手机的具体响应。','')
 return out.join('\n')
}
module.exports={read,report}
if(require.main===module){
const md=report(read()),file=path.join(__dirname,'stack.md')
if(process.argv[2]==='--record'&&!fs.existsSync(file))fs.writeFileSync(file,md,{flag:'wx'})
assert.equal(fs.readFileSync(file,'utf8'),md)
console.log('Adobe joint settings verified against six single adjustments')
}
