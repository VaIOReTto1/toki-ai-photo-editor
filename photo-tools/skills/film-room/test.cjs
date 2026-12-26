const assert=require('node:assert/strict')
const rows=require('./catalog.json'),search=require('./search.js')(rows)
const groups={'单图观察':389,'场景':96,'工具':72,'教程':54,'实拍对照':52,'专家稿':28}
for(const [g,n] of Object.entries(groups))assert.equal(search('',g).length,n)
for(const r of rows){
  assert.deepEqual(search(r.id.toLowerCase()),[r])
  for(const id of r.refs)assert.equal(search(id).length,1)
  for(const [,url] of r.links)assert(['http:','https:'].includes(new URL(url).protocol))
}
const cases=['侧脸发暗和服肩膀太亮','室内猫毛白成一片','蓝天樱花','夜樱路面','东京塔 直闪','下雨天打伞的人像','雨夜霓虹','山里有雾','林间绿色','雨天站台','雪景发灰','教堂亮窗','强度太低','手机导出色差','批量','前后对照','人像选区','风格匹配','富士 RAF 虫纹','凡尔赛宫','低光噪点','铁路逆光电线','原图更好','雨天街景']
const expected='D01 D02 D03 D04 D05 D06 D07 D08 D09 D10 D11 D12 D13 D14 K01 K02 K03 K04 T01 G038 T16 Q05 D13 D07'.split(' ')
cases.forEach((q,i)=>assert.equal(search(q)[0]?.id,expected[i],q))
const material=['AI涂抹感','人像高光发白','明暗细节 偏粉','京都夜街','水下摄影','玫瑰变暗','婚礼白纱','早茶竹笼','五审','审美 大胆调整','逐张分析','套模版']
const picks='D15 D15 D15 X06 X08 X10 X09 X12 D16 D16 D17 D17'.split(' ')
material.forEach((q,i)=>assert.equal(search(q)[0]?.id,picks[i],q))
assert.equal(search('','本轮对照').length,12)
const studies=['五稿选片','黄叶婚照','夜樱花束','逆光云层','桥底云影','雪路脚印','护士鲨','鸡蛋夹馅','港池水面','羽翼树冠','白崖风暴','夕阳海浪']
studies.forEach((q,i)=>assert.equal(search(q,'同题对照')[0]?.id,'Y'+String(i+1).padStart(2,'0'),q))
assert.equal(search('','同题对照').length,studies.length)
const measured=['高光滑杆','草原大象','鱼鳞水色','阴面石块','罂粟花瓣','冰岛斜光','海湾石滩','额头转折','白盘菜叶','罗马双景','雪岸反光','富士山樱花','衣服基准','云雾山谷','红通道归零','林间黄叶','石墙肖像','船屋窗光','冬日暖光','石墙白花','街头拍手','西瓜街摊','岩洞婚纱','瀑布与潭水','蜗牛叶弧','草地球衣','海底碎石','暗背景坡面','黑衣浅墙','山谷公路','圣哥达山口','幼苗黄花','车站与方尖碑','慕纳尔人像']
measured.forEach((q,i)=>assert.equal(search(q,'实测复核')[0]?.id,'Z'+String(i+1).padStart(2,'0'),q))
assert.equal(search('','实测复核').length,measured.length)
assert.deepEqual(search('B05 a4507').map(r=>r.id),['B05','a4507'])
assert.deepEqual(search('D99'),[])
assert.deepEqual(search('xyzzz'),[])
const page=require('node:fs').readFileSync(__dirname+'/暗房查阅.html','utf8')
const code=page.split('<script>')[1].split('</script>')[0]
assert(!code.includes('/*TONES*/'))
assert.doesNotThrow(()=>new Function(code))
const seven=require('./tone-comparison.json')
assert(seven.length===7 && seven.some(z=>z[1]<0) && seven.some(z=>z[1]>0))
const updates=['适度日式胶片感','iOS参数','暗部方向','猫咪杯','亮调间距','零调整对照','分歧试稿']
updates.forEach((q,i)=>assert.equal(search(q)[0]?.id,'D'+(18+i),q))
const audits=['蒙版落点','红字没变','脸颈断层','灯牌笔画','换位复评','关闭一层']
audits.forEach((q,i)=>assert.equal(search(q)[0]?.id,'D'+(25+i),q))
const recap=['同点追踪','曲线配色交叉','白浪雪峰','暗衣反射','光源色分离','局部净收益']
recap.forEach((q,i)=>assert.equal(search(q)[0]?.id,'D'+(31+i),q))
const newer=['额头错觉', '替落选稿辩护', '揭晓回执', '框落在披肩', '底稿先过亮', '卷发铜色', '落选稿检查', '入围稿换位', '地毯泛粉', '喷泉水弧', '黄墙变绿', '峡谷土路', '地球仪窗光', '同像素误判', '相依白裙', '照亮挂钟', '池边白花', '灯雪脚印', '底稿初选换位']
newer.forEach((q,i)=>assert.equal(search(q)[0]?.id,'D'+(37+i),q))
assert.equal(search('','判断卡').length,55)
console.log(rows.length+' 个编号、关联项、来源链接格式与 '+(cases.length+material.length+studies.length+measured.length+updates.length+audits.length+recap.length+newer.length)+' 个查询通过')
