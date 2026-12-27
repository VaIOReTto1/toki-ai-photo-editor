// Explicitly select the research index. Ordinary R001 etc. refer to a different collection.
const fs=require('node:fs')
const path=require('node:path')
const norm=s=>s.normalize('NFKC').toLowerCase().trim()
const groups={base:'旧两轮选练前',own:'旧两轮选练后',new:'首批盲测',follow:'独立追测',global:'同题选底稿'}

function loadCases(){
  const file=path.resolve(__dirname,'../../research/practice/reader/选稿复盘.html')
  if(!fs.existsSync(file))throw new Error('未找到配套的选稿复盘页，请在完整项目中运行。')
  // The HTML is a data container here. Never evaluate its scripts.
  const s=fs.readFileSync(file,'utf8')
  const head='<script id="records" type="application/json">'
  const at=s.indexOf(head)
  const end=s.indexOf('</script>',at+head.length)
  if(at===-1||end<0)throw new Error('复盘数据格式不完整。')
  return JSON.parse(s.slice(at+head.length,end))
}

function select(rows,tokens){
  const words=tokens.map(norm).filter(Boolean)
  if(!words.length)return []
  const exact=w=>/^(?:[a-z]+\d+\.\d+|[trg]\d{3}|a\d{4}|\d+_\d+|(?:(?:train|val|test)\/)?img_\d+)$/i.test(w)
  const ids=words.filter(exact),terms=words.filter(w=>!exact(w))
  const hits=[]
  for(const r of rows){
    const keys=norm(r.key).split(' · ')
    const hit=ids.findIndex(w=>keys.includes(w)||['train/','val/','test/'].some(prefix=>keys.includes(prefix+w)))
    if(ids.length&&hit===-1)continue
    if(terms.length){
      const text=norm(JSON.stringify(r))
      if(!terms.every(w=>text.includes(w)))continue
    }
    hits.push({r,hit})
  }
  if(ids.length)return hits.sort((x,y)=>x.hit-y.hit).map(x=>x.r)
  // Rotate over the available sets so common historic subjects don't hide the comparison.
  const buckets=Object.keys(groups).map(k=>hits.filter(h=>h.r.kind===k).map(h=>h.r))
  const order=[]
  for(let i=0;order.length<hits.length;i++){
    const next=buckets.map(bucket=>bucket[i]).filter(Boolean)
    if(!next.length)throw new Error('有无法识别的复盘分组。')
    order.push(...next)
  }
  return order
}
function read(args){
  const full=args.includes('--full')
  const q=args.filter(a=>a!=='--full')
  if(!q.length){console.log('node find.cjs 复盘 W5.1 W5.7  或  node find.cjs 复盘 T033 --full  或  node find.cjs 复盘 G001 --full  或  node find.cjs 复盘 白衣 脸');return}
  const matches=select(loadCases(),q)
  if(!matches.length){console.log('复盘里没有匹配项。可改用题号或画面中可见的词。');return}
  const limit=full?2:8
  console.log('查到 '+matches.length+' 条，显示 '+Math.min(matches.length,limit)+' 条。来自研究缩图，只查当时取舍，不套用参数。')
  for(const r of matches.slice(0,limit)){
    console.log('\n'+r.key+' · '+groups[r.kind]+' · '+r.topic+' · '+r.outcome)
    console.log(r.title+'\n'+r.tags.join('　'))
    if(full){
      for(const [group,pairs]of r.sections){
        console.log('【'+group+'】')
        for(const [key,value]of pairs)console.log(key+'　'+value)
      }
    }else{
      console.log((r.kind==='new'||r.kind==='follow'?'第一轮意见　':'复看　')+r.summary)
    }
    console.log((r.kind==='new'?'漏选检查　':r.kind==='follow'?'第二轮意见　':r.kind==='global'?'成片验收　':'下次试法　')+r.lesson)
  }
  if(!full)console.log('\n按题号加 --full 查完整过程和各轮理由。')
}
module.exports={loadCases,select,read}
