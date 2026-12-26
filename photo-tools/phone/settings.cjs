'use strict'
const assert = require('node:assert/strict')
const fields=['light.exposure','light.brilliance','light.highlights','light.shadows','light.contrast',
  'light.brightness','light.blackPoint','color.saturation','color.vibrance','color.temp','color.tint',
  'detail.sharpness','effects.definition','detail.noise','effects.vignette']
const names = '曝光 鲜明度 高光 阴影 对比度 亮度 黑点 饱和度 自然饱和度 色温 色调 锐度 清晰度 噪点消除 晕影'.split(' ')
const zero = () => Object.fromEntries(names.map(n=>[n,0]))
function numeric(value,i,ev) {
  if (ev && i===0) return Number.isFinite(value) && Math.abs(value)<=5 && Math.abs(value*100-Math.round(value*100))<1e-7
  return Number.isInteger(value) && value<=100 && value>=([11,12,13].includes(i)?0:-100)
}
function check(map,ev=false) {
  assert.deepEqual(Object.keys(map).sort(),[...names].sort(),'Provide all 15 adjustments, including zero')
  names.forEach((k,i)=>assert.ok(numeric(map[k],i,ev),k+(ev && !i?' (EV)':'')+' out of range'))
  return map
}
function line(s){
  assert.ok(typeof s==='string' && s.trim().length && !/[\r\n|]/.test(s),'Use a nonempty, single-line label')
  return s.trim()
}
function aspect(r) {
  if(r.aspect!=='原幅'||!r.pixels)return line(r.aspect)
  const [w,h]=r.pixels
  assert.ok([w,h].every(x=>Number.isInteger(x)&&x>0))
  const gcd=(x,y)=>y?gcd(y,x%y):x
  const d=gcd(w,h)
  return w/d+':'+h/d+'（原幅）'
}
function table(recipes) {
  assert.ok(recipes.length>0 && recipes.length<=20)
  const row=xs=>'| '+xs.join(' | ')+' |'
  const columns=f=>recipes.map(f)
  for (const r of recipes) check(r.ios)
  return [row(['调节参数',...columns((r,i)=>String.fromCodePoint(0x2460+i)+' '+line(r.name))]),
    row([':---',...columns(()=>'---:')]),
    ...names.map(k=>row([k,...columns(r=>r.ios[k]>0?'+'+r.ios[k]:String(r.ios[k]))])),
    row(['滤镜',...columns(r=>line(r.filter))]),
    row(['裁剪比例',...columns(aspect)])].join('\n')
}
function toStudio(recipe) {
  table([recipe])
  assert.ok(recipe.filter==='无' && recipe.aspect==='原幅','This path cannot reproduce Apple filters or crops')
  const {studio,ios}=recipe
  check(studio,true)
  line(recipe.reason)
  line(recipe.translation)
  // All settings are explicit. Exposure is the editor's EV. The vignette control
  // in this file describes edge darkening, but Photo Studio uses positive for white.
  const controls=Object.fromEntries(fields.map((f,i)=>{
    const value=studio[names[i]]
    return [f,value && f==='effects.vignette' ? -value : value]
  }))
  assert.ok(Object.values(controls).some(Boolean),'Use the neutral test, not an unchanged candidate')
  return {controls,ios}
}
function blank() {
  return {name:'',filter:'无',aspect:'原幅',ios:zero(),studio:zero(),reason:'',translation:''}
}
module.exports={fields,names,zero,check,table,toStudio,blank,line}
if (require.main===module) {
  const files=process.argv.slice(2)
  console.log(files.length?table(files.map(f=>JSON.parse(require('node:fs').readFileSync(f)))):JSON.stringify(blank(),null,2))
}
