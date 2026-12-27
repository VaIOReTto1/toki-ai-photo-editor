'use strict'
// Post-lock examination of a single red-channel operation using already saved calibration records.
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path')
const {load,patches,centers,specs}=require('./chart.cjs')
const {predict}=require('./chart-fit.cjs')
const {profiles}=require('../../../../phone/meitu-preview.cjs')
const recipes=require('./chart-results.json')
const key='HSL-饱和度-红色'
const diff=(a,b)=>Math.max(...a.map((v,j)=>Math.abs(v-b[j])))
const y=([r,g,b])=>.2126*r+.7152*g+.0722*b
const span=a=>Math.max(...a)-Math.min(...a)
const clean=n=>Math.round(n*1000)/1000||0
const round=n=>(clean(n)>0?'+':'')+clean(n)
const format=a=>a.map(clean).join(' / ')
const changed=(a,b)=>[clean(y(a)-y(b)),clean(span(a)-span(b))]
function inspect(){
 assert.deepEqual(specs.red,{channelTarget:'red',channelSaturation:-21})
 const records=load()
 const actual=centers(records,'red'),blank=centers(records,'unchanged')
 const trials=Object.keys(profiles).map(level=>{
   const all=Array.from({length:201},(_,i)=>predict({[key]:i-100},level))
   assert.deepEqual(all[100],blank)
   const fit=recipes[level].results.red
   assert.deepEqual(fit.copy.settings,{[key]:-21})
   const copy=all[79],adj=all[100+fit.adjusted.settings[key]]
   return [level,all,copy,adj]
 })
 return patches.map((patch,i)=>{
    const before=blank[i],out=actual[i]
    const models=Object.fromEntries(trials.map(([level,all,copy,adj])=>{
       const vals=all.map(t=>t[i])
       return [level,{copy:copy[i],adjusted:adj[i],
         versions:new Set(vals.map(v=>v.join(','))).size,
         closest:Math.min(...vals.map(v=>diff(v,out)))}]
    }))
    return {id:patch.id,before,out,shift:diff(out,before),models}
 })
}
function report(rows){
 const pick=id=>rows.find(x=>x.id===id)
 const names=['DH','MH','LH'].flatMap(k=>[330,0,30].map(v=>k+v))
 const nearby=names.map(pick)
 assert.equal(rows.length,72)
 const prominent=rows.filter(x=>x.shift>1)
 assert.deepEqual(names.slice().sort(),prominent.map(x=>x.id).sort())
 const rgbCount=target=>rows.filter(x=>diff(target(x),x.before)>1).length
 const orange=nearby.filter(x=>/H30$/.test(x.id))
 assert(orange.every(x=>Object.values(x.models).every(t=>t.versions===1)))
 const t=pick('MH0'),actual=changed(t.out,t.before),local=changed(t.models.base.copy,t.before)
 const o=pick('MH30')
 const text=['# 调红色时，旁边的橙色会怎样','',
 '[实测值](chart-data.json) · [原来的比较](chart.md) · [单色核对](hsl.md) · [离线色卡](study.html)','',
 '读完原先的色卡误差和逐图记录后追加。这里重看相同的红色饱和度 −21 单项测试。没有发出新请求。取每格中心 32 × 32 的平均 RGB，与同一张图零调整的回读比较。用三个通道里变化最大的一项，超过 1 级才记入下表，以免把个别一格的取整差别当成主要变化。阈值只用于列举。这张色卡没有人，不能把橙色色块当成真实肤色。','',
 '实测有 '+rgbCount(q=>q.out)+' 块超过该线，分布在 0° 的红、30° 的橙与 330° 的另一侧。基准模拟照写有 '+rgbCount(q=>q.models.base.copy)+' 块超过。D、M、L 为三档深浅。后三列各自遍历模拟红色饱和度 −100 到 +100 的 201 个整数，对每块分别找与实测最接近的值，列剩下的最大通道绝对差。每格都允许用不同的整数。','',
 '| 色块 | 原始 RGB | Adobe 接口 | 基准照写 | 较弱最小差 | 基准最小差 | 较强最小差 |',
 '| --- | --- | --- | --- | --- | --- | --- |']
 for(const z of nearby)text.push('| '+[z.id,format(z.before),format(z.out),format(z.models.base.copy),
   ...['mild','base','strong'].map(k=>clean(z.models[k].closest))].join(' | ')+' |')
 text.push('','## 同时检查颜色和明暗','',
  '看中间红块 MH0。用最大通道减最小通道表示三通道的跨度，Adobe 接口变了 '+round(actual[1])+' 级，基准模拟照写变了 '+round(local[1])+' 级。单看这一项很接近。可是用 0.2126 R + 0.7152 G + 0.0722 B 看编码亮度，两者分别变了 '+round(actual[0])+' 和 '+round(local[0])+' 级。在一种算法里退红的同时红底也变亮了。','',
  '再看橙块 MH30。实测从 '+format(o.before)+' 到 '+format(o.out)+'，跨度变化 '+round(changed(o.out,o.before)[1])+'。三套模拟逐一查遍，三种深浅的 30° 橙块始终没有变化。本地近似把 30° 设为橙色中心，恰好不受红色项影响，见[实现](../../../../phone/meitu-preview.cjs)。这不说明手机应用也这样处理。仅有每隔 30° 的样本，无法据此画出某款软件完整的选色范围。','',
  '遇到红灯下的合影，先认清灯牌的红和脸上反光的红是否真的需要一起减。调过后还要看亮字与底色、嘴唇与脸颊、围巾暗褶与亮线。嘴唇先灰，或灯牌先变淡发白，就退回红色组，回原图分辨是亮度问题还是染色。色卡里的角度用于观察，不对应新增可识别的颜色名。','')
 return text.join('\n')
}
module.exports={inspect,report,changed}
if(require.main===module){
 const f=path.join(__dirname,'red.md')
 const body=report(inspect())
 if(process.argv[2]==='--record')fs.writeFileSync(f,body,{flag:'wx'})
 assert.equal(fs.readFileSync(f,'utf8'),body)
 console.log('Verified measured red and adjacent colors, 72 patches and 603 single-control settings.')
}
