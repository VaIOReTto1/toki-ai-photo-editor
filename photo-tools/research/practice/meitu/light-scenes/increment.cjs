'use strict'

// New panel comparisons only. This table excludes prior observations, across-page
// differences, repeats, placement tests, unrelated controls, and field photographs.
const {frames:bright}=require('./brightness/sources.json')
const {frames:detail}=require('./detail/sources.json')
const {frames:tint}=require('./tint/sources.json')
const {sky}=require('./controls/sources.json')
const rose=require('./rose/sources.json')

function item(key,url,control,kind,setting,tag,note,scene='白桌文具'){
  return {id:'LS-'+key,urls:[url],scene,control,kind,setting,tags:[tag+control],note}
}

module.exports=[
  item('roseMinus',rose.article,'HSL-明度-红色','direct','图 5 的 0 → 图 6 的 −91','-',
    '第一色圈红色，明度选中。浅粉外瓣比暗红处降得更多。与正向共用同一底图，确认页未见该数值。','蓝紫羽毛上的红玫瑰'),
  item('rosePlus',rose.article,'HSL-明度-红色','direct','图 5 的 0 → 图 7 的 +100','+',
    '同一明度页。浅瓣红通道接近上限而三通道近白仍少。图 8 的九个取样框与图 3 一致，不能把 +100 当保存结果。','蓝紫羽毛上的红玫瑰'),
  item('deskBright',bright.D4.source,'亮度','context','图 3 入口 → 图 4 的 −38','-',
    '入口未显示数值。另篇亮度 0 复核只作起点敏感性检查，不计为第二组。白桌、键盘的分布跨度反向变化。'),
  item('deskSharp',detail.A5.source,'锐化','context','亮度 0 入口 → 锐化 +34','+',
    '锐化的起点未显示，末页仅锐化下有标记。图 6 的确认箭头没有带来新的画面。'),
  item('deskClarity',detail.B5.source,'清晰度','mixed','亮度 0 入口 → 清晰度 +56','+',
    '锐化另有标记，数值未知。不同教程的末图不连作同一次操作。颗粒页先前已计 S-dots。'),
  item('deskTint',tint.T5.source,'色调','mixed','亮度 0 入口 → 色调 +47','+',
    '饱和度与色温也有状态点。和 S-pens、S-coolDesk 共享入口，无法复读前两项。只把本篇入口与色调页计一次。'),
  item('skyBlue',sky.page,'HSL-明度-蓝色','context','图 6 的蓝色饱和度页 → 图 7 的蓝色明度 −100','-',
    '同尺寸七色版。蓝色明度起点未显示，蓝色饱和度留有状态点。天顶变化清楚，水面的范围跨零。不重计另一篇中出现的同场景。','湖边格裙与远处蓝天')
]
