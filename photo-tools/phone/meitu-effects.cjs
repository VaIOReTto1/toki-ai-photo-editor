'use strict'
// Editorial checks only. No lookup by scene, no preset, strength or automatic value edit.
// Evidence IDs refer to research/practice/meitu/sliders/sources.json. They indicate
// historical examples of a control, not a measurement of the proposed sign or value.
const {normalize,keys}=require('./meitu.cjs')

// [what to inspect when increasing, when decreasing, first sign of harm, public examples]
// A blank negative description is deliberate for strength-only fields.
const fields={
  亮度:['看暗面和中间调一起往上时，亮处还有没有余量','看浅墙和人物一起往下时，眼神是否还读得清','街道前后失去深浅或侧脸转折消失就收回',['court','dusk']],
  对比度:['拉开深浅，兼看头发和白衣两端','收拢深浅，留意还有没有主次','深色粘在一起、浅面成片或画面发平都要回看',['marmot']],
  曝光:['整幅偏暗才考虑增加总光量','整幅过亮才考虑减少总光量','与亮度同等效果时比较亮窗和眼窝，实际增益和 EV 换算未知',[]],
  高光:['让亮面更显眼，核对中间调和浅色边界','收有纹理的亮面，兼看浅色衣料以下的中间调','灯芯变灰却没有新细节，或墙面压过头就回退',['cliff','curtain','moon']],
  暗部:['看暗处形状是否分开，兼看阴面路面','让阴面更沉，保留物件间的暗缝','抬出色块、黑衣发灰或深发连成一片就回退',['river']],
  饱和度:['看强色是否压过浅色，检查同一处的明暗关系','看强色和浅色各自淡了多少，最低仍可能留色','高彩度区域的明暗读数可能相反。别凭一个读数补曝光，查脸颊和背景',['less','more','pens']],
  色温:['往暖检查白瓷、白衣与木色','往冷检查雪、背阴处与嘴唇','两处光源不同时保留冷暖差，改完重看明度与浓淡',['cold','warm']],
  色调:['旧例向红紫端，查浅墙、耳廓和嘴唇','旧例向绿端，查皮肤、灰面和天空','同一光下找两块参照，改色后重新检查亮度',['green','rose']],
  光感:['既看提亮范围，也看暖色是否同时更浓','实际负向响应待核，分别看明暗和色浓，不能倒推正向','已经有光的脸、花瓣或背景一起泛亮就收回',['daisies']],
  氛围:['正向响应未分离，逐处对照暗面、亮边和彩色','负向响应未分离，逐处对照暗面、亮边和彩色','说不清单独收益就留零，不预设能平衡光比',[]],
  智能补光:['看受光面、浅色纹理和深色能否同时成立。旧版有分档','','若暗处未受益，白纹先淡或霓虹先变浓就撤回',['desk','neon']],
  褪色:['试图减弱黑白两端的力度，手机单项效果待核','','看瞳孔、鞋底和最亮的云，若只是想让颜色淡就另查饱和度',[]],
  锐化:['优先看细边，顺带看平滑区和噪点','','原尺度下眼镜边多一圈、发梢分叉或天空起砂就退',['clouds']],
  清晰度:['检查相邻明暗和材质起伏，兼看细边','负向实效待核，查纹理和边界是否一起变软','脸颊发硬、衣料像刻线或暗处纹理被抹平就退',['cartoon']],
  颗粒:['看无纹理区有没有新增细点','','天空、脸颊或文字先变脏就撤回，不用于挽救失焦',['tie']],
  色散:['只检查高反差边的颜色错位，作用方向未核','','没有明确的创作目的就留零，不能承诺修正镜头紫边',[]],
  暗角:['旧安卓正方向看外围压暗，中心作参照','旧安卓负方向看外围泛白，中心作参照','四角分开看，换了裁剪范围就重查靠边人物、窗和灯',['darken','whiten']],
  自然光:['光线校正模式，核对现有日照的受光面和投影','','实际响应待核，若原有侧光被抹平或白墙发白就撤回',[]],
  弱光:['光线校正模式，看暗处辨认度、彩噪和灯边','','实际响应待核，若只增加噪点或让夜路变灰就撤回',[]],
  逆光:['光线校正模式，同时看背阴主体、轮廓和窗外','','实际响应待核，若出现白边、主体变平或天光变灰就撤回',[]],
  '色调分离-高光-黄色':['按亮暗给亮部添黄，兼看中性色和浅色花纹','','白瓷或云变黄就收回。需要恢复细节时先查高光',['cat']],
  '色调分离-阴影-蓝色':['按亮暗给阴影添蓝，兼看发丝、下颌和暗墙','','蓝影单项响应待核。暗面青紫、肤色分成两截就撤回',[]]
}
const surfaces={
  红:'唇色、耳廓、红衣和招牌，兼看橙红',
  橙:'脸颊、手、木材和暖灯，兼看红与黄',
  黄:'浅肤、草叶、木墙和食物，兼看橙与绿',
  绿:'树叶、草地和玻璃反光，兼看黄绿与青',
  青:'水面、车窗和背阴的白墙，兼看绿与蓝',
  蓝:'天空、衣料、雪影和水面，兼看青与紫',
  紫:'花瓣、衣料和暗部色斑，兼看蓝与偏红的紫'
}
for(const [hue,targets] of Object.entries(surfaces)){
  const check='同查'+targets
  fields['HSL-色相-'+hue+'色']=['查目标色往哪种邻色移，先核实右端色带','查目标色往哪种邻色移，先核实左端色带',
    check+'。方向未核或目标色很少，优先留零',hue==='红'?['red']:[]]
  fields['HSL-饱和度-'+hue+'色']=['看目标色是否更浓，并回看明暗','看目标色是否更淡，并回看明暗',
    check+'。色相已偏时先别加重',[]]
  fields['HSL-明度-'+hue+'色']=['看该色是否在原来的光里更亮','看该色是否在原来的光里更深',
    check+'。材质发白、同色衣料被压脏或颜色断层就退',[]]
}

function inspectEffects(values){
  const q=normalize(values)
  const items=keys.filter(k=>q[k]).map(name=>{
    const [up,down,guard,refs]=fields[name]
    const watch=q[name]>0?up:down
    if(!watch)throw Error('缺少方向检查 '+name)
    return {name,watch,guard,refs:[...refs]}
  })
  const interactions=[]
  function add(targets,reason){
    const names=targets.filter(k=>q[k])
    if(names.length>1)interactions.push({names,reason})
  }
  add(['亮度','曝光','光感'],'从同一原片分别看，在同一块中间调近似等亮时，选保住白衣、阴面和颜色的一项。')
  add(['智能补光','自然光','弱光','逆光'],'能同设也要逐项撤回。不要把场景名称当作独立选区，检查同一浅面是否被反复改变。')
  add(['高光','暗部'],'看亮暗之间还有几层。受光与背光若挤到一起，先撤收益小的一项。')
  add(['锐化','清晰度','颗粒','色散'],'分别关掉后看同一条边和一块平色。锐边、材质、杂点和彩边要分开认。')
  add(['色温','色调分离-高光-黄色','色调分离-阴影-蓝色'],'用同光源的亮灰、暗灰与肤色查是否重复染色，再重看明暗交界。')
  if(q.褪色)add(['褪色','暗部','对比度','饱和度'],'分清黑白两端、明暗间距和颜色浓淡。取下褪色看需要的层次是否已经存在。')
  const active=items.map(t=>t.name),colours=active.filter(k=>k.startsWith('HSL-'))
  if(q.饱和度&&colours.length)add(['饱和度',...colours],'对照目标色、同色另一物和无关色，排查全局与单色是否互相抵消或叠加。')
  if(q.饱和度||colours.some(k=>k.startsWith('HSL-饱和度-'))){
    const light=['亮度','曝光','光感']
    if(light.some(k=>q[k]))add(['饱和度',...colours.filter(k=>k.startsWith('HSL-饱和度-')),...light],
      '先保留调色，单关整体提亮或压暗。若只是浓色的深浅观感变了，别让中性物和肤色跟着补偿。')
  }
  const lift=active.filter(k=>['亮度','曝光','光感','暗部','高光','智能补光','自然光','弱光','逆光'].includes(k))
  const lightModes=['智能补光','自然光','弱光','逆光']
  if(lift.some(k=>lightModes.includes(k))&&lift.some(k=>!lightModes.includes(k)))
    add(lift,'先单关辅助光，核实相对于基础调整新增了哪一处收益，尤其看浅色纹理。')
  if(q.氛围)add(['氛围',...lift,'对比度','饱和度'],'先单关氛围，分开检查色偏、光比和暗部。不能按灰阶模拟断定实际作用。')
  if(q.色调||q.色温){
    const skin=colours.filter(k=>/-[红橙黄]色$/.test(k))
    if(skin.length)add(['色温','色调',...skin],'校正偏色后重新辨认目标色，检查同光下脸、手、木色和红灯。')
  }
  return {items,interactions}
}
function effectLines(values){
  const {items,interactions}=inspectEffects(values)
  if(!items.length)return []
  return ['逐项复核。参考旧版画面及操作原理，未标定这台手机。',
    ...items.map(t=>t.name+'　'+t.watch+'。'+t.guard+'。'),
    ...interactions.map(t=>'合用检查　'+t.names.join('、')+'　'+t.reason)]
}
module.exports={inspectEffects,effectLines}
