'use strict'
const assert=require('node:assert/strict')
const test=require('node:test')
const {keys,format,parse}=require('./meitu.cjs')
const {prepare,review,reply,run,cropNote}=require('./meitu-direct.cjs')
const sample={
  观察:'路面只有一道夕阳，衣褶在背光处可辨',
  取舍:'保留巷子的深浅，略收衣料的蓝',
  验收:'留意脚下阴影和夕阳之间的分界',
  调整:[['暗部',5,'袖口折痕'],['高光',-8,'墙上的亮边'],['色温',2,'背光衣料偏冷'],['HSL-饱和度-蓝色',-7,'衣物暗面的蓝偏重'],['色调分离-高光-黄色',3,'墙面仍需留住夕阳的颜色']],
  同色:'瓦片、车窗和衣料都带蓝'
}
const plan=prepare(sample)
const after={...sample,反馈:'想把巷子的阴影再留深一点',调整:[['暗部',0,'让路面保留深浅'],['高光',-3,'日光仍应发亮']]}
const patch=(delta,prior=null)=>prepare({...sample,...delta},prior)
const crop={参考尺寸:[3000,4000],比例:[4,5],左:0,右:0,上:50,下:200,定位:'收掉下沿杂物',保留:'留出鞋尖下的空隙'}

test('one ordered block with a short explanation outside the paste area',()=>{
  const ans=reply(patch({裁剪:crop}))
  assert(ans.startsWith(sample.观察+'。'+sample.取舍+'。'+sample.验收+'。'))
  const block=ans.split('\x60\x60\x60')
  assert.equal(block.length,3)
  assert.equal(block[1],'text\n'+plan.block+'\n')
  assert.equal(plan.block.split('\n').length,22)
  assert.match(block[2],/手动裁剪用 4∶5/)
  assert.doesNotMatch(block[1],/日光|瓦片|手动|鞋尖|上版|建议/)
  assert.deepEqual(parse(plan.block),plan.values)
  assert.deepEqual(Object.keys(plan.values),keys)
  assert.equal(format(plan.values),plan.block)
  const audit=review(plan)
  assert.match(audit,/单关暗部/)
  assert.match(audit,/同色与邻色/)
  assert.match(audit,/未验证手机/)
  assert.doesNotMatch(ans,/全稿减去|同色与邻色|147 个|偏强|相册/)
})

test('warn about compounding light only where the neutral strip shows an overlap, keep alerts out of chat',()=>{
  const {同色,...plain}=sample
  const doc=prepare({...plain,调整:[['亮度',10,'暗衣'],['曝光',10,'脸'],['高光',-20,'灯面']]})
  assert.match(review(doc),/中间调同向提亮　亮度、曝光/)
  assert.match(review(doc),/亮面有相反作用/)
  assert.doesNotMatch(reply(doc),/同向提亮|相反作用|合成灰阶/)
  assert.doesNotMatch(review(prepare({...plain,调整:[['曝光',10,'脸']]})),/同向提亮|相反作用/)
  const dark=prepare({...plain,调整:[['曝光',-10,'浅墙'],['高光',-20,'灯面']]})
  assert.match(review(dark),/亮面同向压暗/)
})
test('feedback replaces only named values, reissues from source and records withdrawn HSL/split',()=>{
  const revised=prepare(after,plan.block.replaceAll('\n','\r\n')+'\r\n')
  assert.equal(revised.block,format({...plan.values,高光:-3,暗部:0}))
  assert.match(review(revised),/沿用的非零项　色温 \+2、HSL-饱和度-蓝色 -7、色调分离-高光-黄色 \+3/)
  assert.match(reply(revised),/回到原图/)
  assert.deepEqual(revised.changed.map(x=>[x.name,x.from,x.to]),[['高光',-8,-3],['暗部',5,0]])
  const {同色,...newplan}=after
  const end=prepare({...newplan,调整:[['HSL-饱和度-蓝色',0,'恢复蓝瓦'],['色调分离-高光-黄色',0,'保留自然墙色']]},revised.block)
  assert.equal(end.block,format({高光:-3,色温:2}))
  assert(!end.block.includes('HSL'))
  assert.match(review(end),/蓝色 -7 → 0/)
  assert.doesNotMatch(reply(end),/蓝瓦/)
  for(const [edit,old] of [
    [after,null],[sample,plan.block],[after,'暗部 +5'],[after,plan.block+'\n\n'],
    [after,plan.block.split('\n').reverse().join('\n')],[{...after,调整:[['暗部',5,'相同']]},plan.block],
    [{...after,调整:[['色调',0,'无此项']]},plan.block]
  ])assert.throws(()=>prepare(edit,old))
})
test('no silent zero block on a better original or when withdrawing the last adjustment',()=>{
  const keep={观察:'轮廓清晰',取舍:'保留树干的深色',验收:'黄叶仍有前后',调整:[],保留原片:true}
  const q=prepare(keep)
  assert.equal(q.block,null)
  assert.doesNotMatch(reply(q),/\x60|亮度/)
  assert.match(reply(prepare({...keep,裁剪:crop})),/保留原片光色/)
  assert.throws(()=>run(['--text'],()=>JSON.stringify(keep)))
  const r=prepare({...keep,反馈:'还是原片好'},plan.block)
  assert.equal(r.changed.length,5)
  assert(r.changed.every(x=>x.to===0))
  assert.throws(()=>prepare({...keep,反馈:'恢复暗部',保留原片:false,调整:[['暗部',0,'退']]},format({暗部:3})))
})
test('rejected plans never turn into partial blocks, extra controls or unsupported manual steps',()=>{
  for(const partial of [
    {观察:' '},{取舍:sample.观察},{验收:'说明\n高光 +2'},{观察:'\x60\x60\x60text'},
    {同色:''},{同色:undefined},{未核实:1},{保留原片:true},{调整:[]},
    {调整:[...sample.调整,['高光',-8,'重复']]},{调整:[['暗部',12]]},{调整:[['色调',-2,'']]},
    ...['色调分离-阴影-橙色','HSL-饱和度-粉色','HSL-色相-洋红色','局部调色','RGB曲线','滤镜','AI曝光','裁剪比例'].map(k=>({调整:[...sample.调整,[k,3,'不可用']]})),
    ...[0,0.5,-1,101,'+1',NaN,Infinity].map(v=>({调整:[...sample.调整,['逆光',v,'边缘']]}))
  ])assert.throws(()=>patch(partial))
})
test('the published walkthrough reproduces the exact revision, crop-only response and area syntax',()=>{
  const text=require('node:fs').readFileSync(require('node:path').join(__dirname,'直接给参数.md'),'utf8')
  const cases=[...text.matchAll(/\x60{3}json\n([\s\S]+?)\n\x60{3}/gu)].map(m=>JSON.parse(m[1]))
  assert.equal(cases.length,4)
  const [start,feedback,composition,regions]=cases
  const first=prepare(start),next=prepare(feedback,first.block)
  assert.equal(first.block,format({高光:-12,'HSL-饱和度-蓝色':-5}))
  assert.equal(next.block,format({高光:-12}))
  assert.equal(next.block.split('\n').length,20)
  assert.doesNotMatch(reply(next),/HSL-|同色与邻色/)
  assert.match(reply(prepare(composition)),/4∶5/)
  assert.equal(prepare(composition).block,null)
  assert.equal(require('../../sites/film-room/desk/relations.cjs').windows(regions,180,135).length,3)
})
test('crop is manual, checks the displayed dimensions and does not confuse width and height',()=>{
  assert.match(cropNote(crop),/左边不动，右边不动，上裁约 1.3%，下裁约 5%/)
  assert.match(cropNote({...crop,参考尺寸:[2160,1440],比例:[5,4],左:112,右:368,上:0,下:96}),/左裁约 5.2%，右裁约 17%，上边不动，下裁约 6.7%/)
  for(const p of [{上:-1},{比例:[5,4]},{右:3000},{左:0.5},{下:0},{保留:''},{左:undefined},{定位:'A\nB'},{参考尺寸:[0,10]}])assert.throws(()=>cropNote({...crop,...p}))
})
test('only declared fields survive. Commands produce text, a dry run or one response',()=>{
  const files=new Map([[0,JSON.stringify(sample)],['plan.json',JSON.stringify(after)],['prior.txt',plan.block]])
  const read=file=>files.get(file)
  assert.equal(run(['--text','-'],read),plan.block)
  assert.equal(run([],read),reply(plan))
  assert.equal(run(['--review','--from','prior.txt','plan.json'],read),review(prepare(after,plan.block)))
  assert.throws(()=>run(['--text','--review'],read))
  assert.throws(()=>run(['--from','-'],read))
  assert.throws(()=>run(['plan.json','other.json'],read))
  assert.throws(()=>run([],()=>'{'))
  const many=patch({调整:[...sample.调整,...['自然光','智能补光','弱光','逆光','清晰度','颗粒','色散','暗角','光感','氛围','褪色'].map(k=>[k,3,'文本兼容测试'])]})
  assert.match(review(many),/辅助光/)
  assert.match(review(many),/灰阶与色块不验证/)
  assert.equal(parse(many.block).色散,3)
})
