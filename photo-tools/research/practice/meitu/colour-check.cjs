'use strict'
// Descriptive only. No rendered photographs, ballots, selections or preferences.
const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict')
const {createHash}=require('node:crypto')
const {lines,pad}=require('./stock.cjs')
const {format,fromCode}=require('../../../phone/meitu.cjs')
const {diagnose}=require('../../../phone/meitu-colour.cjs')
const order=[...'红橙黄绿青蓝紫']
const activated=(q)=>Object.keys(q).filter(k=>k.startsWith('HSL-')&&q[k])
function parts(row){
 const m=row.match(/^HSL-(?:色相|饱和度|明度)-([红橙黄绿青蓝紫])色$/u)
 assert(m);return m[1]
}
function compare(a,b,n){
 let both=false
 for(let i=0;i<a.length;i++){
   if(a[i].peak<n||b[i].peak<n)continue
   both=true
   if(a[i].delta.some((d,k)=>Math.abs(d)>=n&&Math.abs(b[i].delta[k])>=n&&d*b[i].delta[k]<0))return 2
 }
 return both?1:0
}
function evaluate(each,threshold){
 const out=new Map()
 const fields=Object.keys(each)
 for(const [i,a]of fields.entries())for(const b of fields.slice(i+1)){
   const x=parts(a),y=parts(b)
   if(x===y)continue
   const key=order.filter(v=>v===x||v===y).join('、')
   out.set(key,Math.max(out.get(key)||0,compare(each[a],each[b],threshold)))
 }
 return out
}
function series(){
 const seen=new Set(),items=[]
 for(const [title,root,start,end]of [['首测','',1,25],['留出原流程','control/',26,50],
                                      ['留出修订','',26,50],['补测','transfer/',1,25]]){
   for(let n=start;n<=end;n++){
     const records=new Map(lines(root+'measure/'+pad(n)).map(r=>[r.id,r]))
     for(const row of lines(root+'authors/'+pad(n))){
       for(const k of ['M','N']){
          const q=fromCode(row.options[k].code),text=format(q),used=activated(q)
          assert.equal(createHash('sha256').update(text).digest('hex'),records.get(row.id)[k].text)
          seen.add(text)
          const data=used.length?diagnose(q):{each:{}}
          assert.deepEqual(Object.keys(data.each),used)
          items.push({title,used:used.length,soft:evaluate(data.each,1),firm:evaluate(data.each,3)})
       }
     }
   }
 }
 assert.equal(items.length,3000);assert.equal(seen.size,3000)
 return items
}
function table(head,rows){
 const line=values=>'| '+values.join(' | ')+' |'
 return [line(head),line(head.map(()=>'---')),...rows.map(line),'']
}
function stats(rows){
 return [rows.length,rows.filter(r=>r.used).length,rows.filter(r=>r.soft.size).length,
   ...['soft','firm'].flatMap(k=>[1,2].map(t=>rows.filter(r=>[...r[k].values()].some(v=>v>=t)).length))]
}
function report(){
 const data=series()
 const buckets=['首测','留出原流程','留出修订','补测']
 const rows=[['全部',...stats(data)],...buckets.map(label=>[label,...stats(data.filter(q=>q.title===label))])]
 const pairs=[]
 for(let i=0;i<order.length-1;i++){
   const key=order.slice(i,i+2).join('、')
   const list=data.filter(q=>q.soft.has(key))
   pairs.push([key,list.length,...['soft','firm'].flatMap(k=>[1,2].map(t=>list.filter(r=>r[k].get(key)>=t).length))])
 }
 return ['# 两种 HSL 颜色会不会动到同一块','',
   '这是对已写的参数追加的合成色块检查，不读研究照片和评语，也不改选稿。以[本地模拟](../../../phone/美图参数.md)为限。相邻颜色的范围由模型设定，不能由此证明手机的实际分色范围。','',
   '每份完整参数用相同的 147 个色块重算。其余项保持原值，在基准力度下每次仅关一行 HSL。若两行分属不同色名，且都让同一色块至少一个通道达到指定变化量，记重叠。若在同一通道还存在达到该量的相反方向变化，记反向。反向是重叠的子集，可能只是色相在转动，不能凭数字判断失败。','',
   '列名 1 和 3 为 8 位 RGB 码值门槛，同时列出来看轻微改变的影响。它们不是人眼可见的标准。每份参数在每列最多计一次。各稿均计入，留出组用同一批输入，不当作不同照片。','',
   ...table(['题组','全部稿','有 HSL','至少两色','重叠 1','反向 1','重叠 3','反向 3'],rows),
   '## 复核几组相邻色','',
   ...table(['色名','同时使用','重叠 1','反向 1','重叠 3','反向 3'],pairs),
   '同稿可以出现在多行，不要相加。粉色和洋红色未列入可用字段。为每个色块提供基准值、逐项差和三档整组差的命令见[颜色检查](../../../phone/美图参数.md#检查-hsl-会影响哪些相邻颜色)。','',
   '回到真实画面时，先找与目标相邻的颜色。例如橙黄衣料、受暖光的肤色和木墙，先关掉其中一行，确认保护物有没有变化，再决定是否留下。相同色块无法判断距离、选区或身份。实际交付仍为一段完整文本。',''].join('\n')
}
module.exports={evaluate,compare,stats,report}
if(require.main===module){
 const pathout=path.join(__dirname,'colour-check.md')
 assert(process.argv.length===2||process.argv.length===3&&process.argv[2]==='--record')
 const written=report()
 if(process.argv[2]==='--record'&&!fs.existsSync(pathout))fs.writeFileSync(pathout,written,{flag:'wx'})
 assert.equal(fs.readFileSync(pathout,'utf8'),written)
 console.log('Checked 3,000 proposals for HSL overlap on synthetic swatches')
}
