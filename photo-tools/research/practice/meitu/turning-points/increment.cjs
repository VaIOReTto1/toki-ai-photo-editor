'use strict'

// Index the visible endpoints. A shared comparison cannot be counted once per tag.
// Any change in multiple fields remains mixed regardless of where the toolbar stops.
const wedding=require('./wedding/sources.json').article
const paper=require('./paper/sources.json').article
const hotel=require('./hotel/sources.json').K12_24.url
const index={
  wedding:[wedding,'窗帘前的白裙与花束'],
  paper:[paper,'红色包装纸和金字'],
  blue:[require('./tones/sources.json').article,'木桌旁的蓝绿衣人像'],
  shop:[require('./hue-more/shop.json').article,'球衣店黄衣人像'],
  hotel:[hotel,'酒店壁灯下的双人像']
}
function row(key,group,setting,control,kind,tags,note){
  const [url,scene]=index[group]
  return {id:'TP-'+key,urls:[url],scene,setting,control,kind,tags,note}
}
module.exports=[
  row('dressLight','wedding','图 11 阴影 +9 → 图 12 亮度 −13','亮度','context',['-亮度'],
    '亮度起点未展示。两图状态栏时间一致。窗帘褶皱降幅大于深叶，发顶小块不确定。'),
  row('dressGrain','wedding','图 13 肤色页 → 图 14 颗粒 38','颗粒','mixed',['+颗粒'],
    '有肤色操作和缩放变化。20 处中 19 处相邻像素亮差增加，不能解释为纹理改善。'),
  row('dressClarity','wedding','图 14 颗粒 38 → 图 15 清晰度 −21','清晰度','context',['-清晰度'],
    '带线三角。颗粒留值、清晰度起点未知，缩放改变。花瓣较宽的起伏减弱，脸和墙仍有很多细点。'),
  row('paperRed','paper','图 17 红色三项 0 → 图 18 色相 +3、饱和度 +11、明度 +34','红色 HSL 三项','mixed',
    ['+HSL-色相-红色','+HSL-饱和度-红色','+HSL-明度-红色'],
    '红色选中，同一起点。平纸亮度增量更大，翻边通道差增量更大，三项只计一次。'),
  row('orangeSat','blue','图 2 入图 → 图 3 橙色饱和度 −38','HSL-饱和度-橙色','mixed',['-HSL-饱和度-橙色'],
    '黄色 −43 只见覆字，作者另谈明度和曝光，不能拆分。手臂和木桌彩度的降幅均比面颊大。'),
  row('hotelLight','hotel','图 24 工具入口 → 图 25 亮度 +23','亮度','context',['+亮度'],
    '入口没有亮度读数。顶棚的升幅大于黑西服，面颊框结果易受位置影响。'),
  row('hotelDenoise','hotel','图 26 锐化 0 → 图 27 降噪 100','降噪等','mixed',[],
    '带线三角下也有点，中间操作不明。顶棚和地毯的细小亮差下降。降噪不在文字字段内。'),
  row('shopBack','shop','图 7 亮度 0、图 8 同景 → 图 9 逆光 100','逆光','context',['+逆光'],
    '逆光自身起值未知。左右两件白衫都变亮。图 8 的 0 不能当闪光灯读数，图 10、11 的普通闪光灯另记。'),
  row('hotelBack','hotel','图 27 降噪 100 → 图 28 逆光 42','逆光','mixed',['+逆光'],
    '作者还写了暗处校正，缺中间态。顶棚增量超过两块面颊，壁灯灯芯很少动。')
]
