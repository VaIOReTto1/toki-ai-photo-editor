'use strict'
// Study the controls on a fixed grey strip. No photograph, reference or preference enters the calculation.
const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict')
const {createHash}=require('node:crypto')
const {greyStrip}=require('../../../phone/meitu-meter.cjs')
const {fromCode,parse,format,keys}=require('../../../phone/meitu.cjs')
const {lines,pad}=require('./stock.cjs')
const probes=[32,64,128,192,224]
function sample(q,model){
 const strip=greyStrip(q,model)
 const read=x=>strip.find(v=>v.in===x).y
 const [low,a,mid,b,high]=probes.map(read)
 // Round once more before testing equality of decimal hundredths.
 return {low:low-32,mid:mid-128,high:high-224,span:Math.round((b-a-128)*100)/100}
}
function direction(x){return x<0?0:x===0?1:2}
function probe(q){
 const full=sample(q,'base')
 const sans=q.对比度?sample({...q,对比度:0},'base'):full
 return {...full,alone:full.span-sans.span,sign:direction(q.对比度),
   changes:Math.sign(sample(q,'mild').span)*Math.sign(sample(q,'strong').span)<0}
}
function recipes(){
 const seen=new Set(),ids=new Set(),used=new Set(),pool=[]
 for(const [label,root,start,stop,pick] of [
    ['首测','',1,25,'c'],['留出原流程','control/',26,50,'e'],['留出修订','',26,50,'d']]){
    const kept=new Map(lines('decisions/'+pick).map(r=>[r.id,r.Q]))
    for(let n=start;n<=stop;n++){
       const frozen=new Map(lines(root+'measure/'+pad(n)).map(m=>[m.id,m]))
       for(const r of lines(root+'authors/'+pad(n))){
          ids.add(r.id)
          assert(kept.has(r.id))
          for(const k of ['M','N']){
            const q=fromCode(r.options[k].code),s=format(q)
            assert.deepEqual(q,parse(s))
            assert.equal(createHash('sha256').update(s).digest('hex'),frozen.get(r.id)[k].text)
            seen.add(s)
            for(const code of keys)if(q[code])used.add(code)
            pool.push({label,id:r.id,k,keep:k===kept.get(r.id),...probe(q)})
          }
       }
    }
 }
 assert.equal(pool.length,2400)
 assert.equal(ids.size,900)
 return {pool,distinct:seen.size,unused:keys.filter(key=>!used.has(key))}
}
function med(rows,field){
  if(!rows.length)return '—'
  const a=rows.map(x=>x[field]).sort((a,b)=>a-b)
  const value=(a[Math.floor(a.length/2)]+a[Math.floor((a.length-1)/2)])/2
  return (value>0?'+':'')+value.toFixed(1)
}
function table(rows,tag){
 const cells=Array.from({length:3},()=>[])
 for(const r of rows)cells[r.sign].push(r)
 const lines=[]
 for(const [i,list] of cells.entries()){
   const bins=[0,0,0]
   for(const x of list)bins[direction(x.span)]++
   assert.equal(bins[0]+bins[1]+bins[2],list.length)
   const vs=[tag,['负','零','正'][i],list.length,...bins,
      ...['low','mid','high','span','alone'].map(k=>med(list,k)),list.filter(r=>r.changes).length]
   lines.push('| '+vs.join(' | ')+' |')
 }
 return lines
}
function report(){
 const {pool,distinct,unused}=recipes()
 const title=['| 试验 | 对比度 | 份 | 距缩 | 持平 | 距增 | 深灰 | 中灰 | 浅灰 | 间距变化 | 只撤对比度前后差 | 强弱反向 |',
              '| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |']
 return ['# 加了对比度，明暗就能拉开吗','',
   '以下是对制稿文字的补充核对，不读照片、不看胜负。把每份参数落在同一条合成中性灰阶上。试验中的灰阶不代表人脸或带颜色的衣物，不能预测美图实机表现。','',
   '共有 900 张不同输入。在本地核对 '+pool.length.toLocaleString('en-US')+' 份完整段落的字段、顺序、程序回读值和记录摘要。逐字符去重后为 '+distinct.toLocaleString('en-US')+' 份。在 43 个研究字段中，始终为零的有'+unused.join('、')+'。出现过一个参数不证明手机能按预期调节。','',
   '先看 [灰阶检查](../../../phone/meitu-meter.cjs)的基准响应。深、中、浅三列为 32、128、224 三块灰的输出亮度减去各自输入。另取 64 和 192，计算输出明暗距离相对原来 128 的变化。距缩、持平、距增按变化的符号逐份计数，间距变化一列给出中位数。数值单位均为 8 位编码亮度，单次亮度先保留到 0.01。','',
   '“只撤对比度前后差”为全套的明暗距离减去只将对比度归零后的距离。正数表示这一项在该组合里使距离更大，组合相对原片仍可能压缩。强弱反向列只计较强和较弱两种假设下，距离相对 128 一正一负的份数，不含一端持平。此表故意关闭锐化、清晰度和暗角，不用灰阶推断分色调整。','',
   '## 写出的所有方案','',...title,...table(pool,'全部'),'',
   '## 各组实际复选留下的参数','',
   '保留原片时没有粘贴段，这里不计入该组。留出的两个组使用相同的 300 个输入，不能相加当作新增照片。','',...title,
   ...['首测','留出原流程','留出修订'].flatMap(label=>table(pool.filter(v=>v.label===label&&v.keep),label)),'',
   '实际取舍仍要回到画面。先指出要拉开的两块，例如侧脸和头发，再查曝光、高光、暗部、光感、补光有没有把两块一起推向中灰。若需要保住雾气、压住正面闪光或者打开逆光表情，明暗距离变小也可能有益。不要把灰阶数字当成选稿目标。',''].join('\n')
}
module.exports={sample,probe,table,med}
if(require.main===module){
 assert(process.argv.length===2||process.argv.length===3&&process.argv[2]==='--record')
 const target=path.join(__dirname,'grey.md'),src=report()
 if(process.argv[2]==='--record'&&!fs.existsSync(target))fs.writeFileSync(target,src,{flag:'wx'})
 assert.equal(src,fs.readFileSync(target,'utf8'))
 console.log('Compared all 2,400 proposed text blocks on synthetic greys')
}
