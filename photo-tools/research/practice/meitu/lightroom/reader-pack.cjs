'use strict'
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path')
const {patches,load,specs,centers}=require('./chart.cjs')
const {predict,targets}=require('./chart-fit.cjs')
const report=require('./chart-results.json')
const {fromCode,normalize,format,parse}=require('../../../../phone/meitu.cjs')
const {lines,pad,table}=require('./stock.cjs')
const chartTitles={
 stop:'曝光 +1',dark:'阴影 +19',high:'高光 −27',curve:'对比度 +20',sat:'饱和度 +15',red:'红色饱和度 −21',
 stopB:'曝光 +0.5',down:'曝光 −1',together:'组合一',subtle:'组合二',unchanged:'零调整'
}
const settings={exposure:'曝光',shadows:'阴影',highlights:'高光',contrast:'对比度',saturation:'饱和度',
 channelSaturation:'红色饱和度',brightness:'亮度'}
const sign=v=>(v>0?'+':'')+v
const read=k=>fs.readFileSync(path.join(__dirname,k),'utf8')
function charts(){
 const data=load()
 assert.deepEqual(Object.keys(specs).sort(),Object.keys(chartTitles).sort())
 const options={}
 for(const [id,name]of Object.entries(chartTitles)){
   const control=id==='unchanged'
   const note=Object.entries(specs[id]).filter(([k])=>k!=='channelTarget').map(([k,v])=>settings[k]+' '+sign(v)).join('、')
   assert(!note.includes('undefined'))
   const model={}
   for(const [k,test] of Object.entries(report)){
     const z={}
     for(const style of ['copy','adjusted']){
       const o=control?{settings:{},mae:0}:test.results[id][style]
       z[style]={settings:o.settings,mae:o.mae,rgb:predict(o.settings,k)}
     }
     model[k]=z
   }
   options[id]={name,control,note,model,actual:centers(data,id)}
 }
 const anchors=new Set(targets.map(t=>t[3]))
 const stack=require('./stack.cjs').read()
 const {samples,series,groups,values}=require('./whites.cjs').study()
 for(const u of Object.values(series))delete u.rgb
 return {options,stack,bounds:require('./bounds.json'),whites:{samples,series,groups,values},patches:patches.map(t=>({...t,anchor:anchors.has(t.id)}))}
}
function pack(study){
 const body=JSON.stringify(study).replaceAll('<','\\u003c').replaceAll('>','\\u003e').replaceAll('&','\\u0026')
 assert(!body.includes('<')&&!body.includes('>'))
 const template=read('reader-template.html'),script=read('reader.js')
 assert(!script.toLowerCase().includes('</script'))
 assert.equal(template.split('%%SCRIPT%%').length,2)
 assert.equal(template.split('%%STUDY%%').length,2)
 return template.replace('%%SCRIPT%%',()=>script).replace('%%STUDY%%',()=>body)
}
function collect(){
 const data=JSON.parse(require('node:child_process').execFileSync('python3',[path.join(__dirname,'writeup.py'),'--json'],{
   encoding:'utf8',maxBuffer:7000000}))
 const source=table()
 assert.equal(data.rows.length,300)
 let edits=0
 for(const [i,r]of data.rows.entries()){
    const q=source[i]
    assert.equal(q.id,r.id)
    const sourceDraft=lines('authors/'+pad(q.cell))[i%12]
    assert.equal(sourceDraft.id,r.id)
    const values=fromCode(sourceDraft.options[r.new.pick].code)
    const settings=normalize(Object.fromEntries(r.new.used.map(v=>{
       const [name,x]=v.split(' ')
       return [name,+x]
    })))
    assert.deepEqual(settings,values)
    if(r.new.pick!=='O'){
       r.paste=format(values)
       assert.deepEqual(parse(r.paste),values)
       edits++
    }else assert.equal(r.new.used.length,0)
 }
 assert.equal(edits,data.rows.filter(x=>x.paste).length)
 return {charts:charts(),...data}
}
function build(record=false){
 const data=collect()
 const file='study.html'
 const html=pack(data)
 assert(Buffer.byteLength(html)<4900000)
 if(record&&!fs.existsSync(path.join(__dirname,file)))fs.writeFileSync(path.join(__dirname,file),html,{flag:'wx'})
 assert.equal(read(file),html)
 return {cases:data.rows.length,anchors:data.charts.patches.filter(q=>q.anchor).length,bytes:Buffer.byteLength(html)}
}
module.exports={charts,pack,collect,build}
if(require.main===module)console.log('Study reader verified',build(process.argv[2]==='--record'))
