'use strict'
// Post-hoc bounds on the existing finite one-control simulator, not app calibration.
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path')
const {patches,load,centers,specs}=require('./chart.cjs')
const {predict,targets}=require('./chart-fit.cjs')
const {profiles}=require('../../../../phone/meitu-preview.cjs')
const names={stop:'曝光 +1',dark:'阴影 +19',high:'高光 −27',curve:'对比度 +20',
  sat:'饱和度 +15',red:'红色饱和度 −21',down:'曝光 −1',stopB:'曝光 +0.5'}
const indices=patches.map((_,i)=>i)
function bound(data,idx) {
  assert(data.length>0&&idx.length>0)
  const worst=data.map(row=>Math.max(...idx.map(i=>row[i])))
  const floor=Math.min(...worst)
  return {min:floor,count:worst.filter(x=>x===floor).length,at2:worst.filter(x=>x<=2).length,at5:worst.filter(x=>x<=5).length}
}
function calculate() {
  const rows=load(),result={}
  const extra=['stopB','down'].map(id=>[id,'exposure','曝光'])
  const anchors=['N64','N128','N192'].map(id=>patches.findIndex(v=>v.id===id))
  assert(anchors.every(v=>v>=0&&v<36))
  const hues=['MH0','MH180'].map(id=>patches.findIndex(v=>v.id===id))
  assert(hues.every(v=>v>=36&&v<72))
  for(const [id,field,item]of [...targets,...extra]){
    assert(names[id]&&typeof specs[id][field]==='number')
    const actual=centers(rows,id)
    const row=result[id]={}
    for(const mode of Object.keys(profiles)){
       const all=Array.from({length:201},(_,j)=>{
          const expected=predict({[item]:j-100},mode)
          assert.equal(expected.length,72)
          return expected.map((rgb,i)=>Math.max(...rgb.map((x,k)=>Math.abs(x-actual[i][k]))))
       })
       const test=field.toLowerCase().includes('saturation')?hues:anchors
       const single=test.map(i=>bound(all,[i]))
       const together=bound(all,test)
       const entire=bound(all,indices)
       for(const v of [entire,together,...single]){
          assert(v.min>=0&&v.min<=255&&v.count>=1&&v.count<=201)
          assert(v.at2<=v.at5&&v.at5<=201)
          assert((v.at5>0)===(v.min<=5)&&(v.at2>0)===(v.min<=2))
       }
       for(const v of single)assert(v.min<=together.min&&v.at2>=together.at2)
       assert(together.min<=entire.min&&together.at2>=entire.at2)
       row[mode]={single,together,entire}
    }
  }
  assert.equal(Object.keys(result).length,8)
  return result
}
function make(data){
 const fmt=v=>v.toFixed(2)
 const lines=['# 允许重新选数值，一个调节项能同时顾全几处？','',
   '[前一次的单点结果](chart.md) · [全部计数](bounds.json) · [可操作色卡](study.html)','',
   '这是读完盲评以后增加的数值核对，只重用前面的 Adobe 连接器色卡。这里问的是现有离线模拟中有无这样的解。美图和 Lightroom 客户端是否有类似边界仍未知。没有从色卡反推手机配方或重选照片。','',
   '对每个单项，把本地对应的一个整数逐格试完 −100 至 +100。其余控件为零。每格得到一组模拟 RGB。将它和 Adobe 同位置的三通道实测平均值相比，在所有指定色块与通道中取最大的绝对差。再从 201 个结果中挑这个最大差最小的一个。表中最小误差是这套模拟允许的最低上限，单位为 8 位编码级。','',
   '## 同时核对两处或三处','',
   '明暗项取深灰 64、中灰 128 和浅灰 192。饱和度取中亮度的红与青。每一列是最大差不超过 2 级时仍能选的整数个数。先让每块单独选，再要求同一数字对它们都成立。使用基准响应。','',
   '| 实测输入 | 64 或红 | 128 或青 | 192 | 同时满足 | 同时考虑时的最小误差 |','| --- | ---: | ---: | ---: | ---: | ---: |']
 for(const [id,{base:v}]of Object.entries(data)){
   const counts=v.single.map(t=>t.at2)
   if(counts.length===2)counts.push('—')
   lines.push('| '+[names[id],...counts,v.together.at2,fmt(v.together.min)].join(' | ')+' |')
 }
 lines.push('','## 把所有 72 块都纳入','',
   '前三个数字是三种模拟各自跨所有块的最小误差。末两列是基准模拟可将 72 块的每个通道都控制在 2 级或 5 级以内的整数个数。','',
   '| 实测输入 | 较弱 | 基准 | 较强 | 基准，允许 2 级 | 基准，允许 5 级 |','| --- | ---: | ---: | ---: | ---: | ---: |')
 for(const [id,v]of Object.entries(data)){
    const row=['mild','base','strong'].map(k=>fmt(v[k].entire.min))
    lines.push('| '+[names[id],...row,v.base.entire.at2,v.base.entire.at5].join(' | ')+' |')
 }
 lines.push('','每一次都允许为这一行数据重新找整数。没有留出色块，因此只解释这张色卡的边界。极少数色块会主导最大差。2 级和 5 级只方便观察，对眼睛可否察觉、材质是否真实没有直接结论。多项合用或使用另一个算法时，上述单项边界不再适用。','')
 return lines.join('\n')
}
function run(record=false) {
 const data=calculate()
 for(const [name,val]of [['bounds.json',JSON.stringify(data,null,2)+'\n'],['bounds.md',make(data)]]){
   const file=path.join(__dirname,name)
   if(record&&!fs.existsSync(file))fs.writeFileSync(file,val,{flag:'wx'})
   assert.equal(fs.readFileSync(file,'utf8'),val)
 }
}
module.exports={bound,calculate,make}
if(require.main===module){run(process.argv[2]==='--record');console.log('Checked 8 Adobe single controls, 3 profiles, all 201 values, 72 RGB patches per value')}
