'use strict'

// These predicates are also embedded by guide.py in the offline handbook.
const lightStudy = (() => {
  const roles = ['单人', '双人', '多人', '背影', '剪影', '环境', '景物', '纪实']
  const times = ['白天', '入暮', '蓝调', '夜晚', '室内', '时段未证']
  const norm = x => String(x ?? '').normalize('NFKC').toLowerCase().trim()
  const aliases = {
    雨夜:'夜晚 雨景', 夜雨:'夜晚 雨景', 雨天:'雨景', 下雨:'雨中', 正在下雨:'雨中',
    夜间:'夜晚', 夜街:'夜晚', 夜景:'夜晚', 晚上:'夜晚', 白昼:'白天', 日间:'白天',
    双人照:'双人', 单人照:'单人', 多人照:'多人', 两人:'双人', 人物:'人像', 群像:'多人',
    便服:'便装', 合照:'合影', 傍晚:'暮色', 黄昏:'暮色', 日常:'便装', 猫咪:'猫', 花墙:'绣球',
    橱窗:'窗', 玻璃窗:'窗', 窗边:'窗', 伞下:'伞', 透明雨伞:'透明伞', 食物:'餐食', 美食:'餐食',
    水族馆:'水族', 街景:'街', 咖啡馆:'咖啡', 咖啡厅:'咖啡', 咖啡店:'咖啡', 低光:'暗光'
  }
  const special = {
    人像:r => roles.slice(0,3).includes(r.role),
    合影:r => ['双人','多人'].includes(r.role),
    暮色:r => ['入暮','蓝调'].includes(r.time),
    雨景:r => ['雨中','雨后','雨具线索'].includes(r.weather) || ['R14','R15'].includes(r.id),
    暗光:r => ['入暮','蓝调','夜晚'].includes(r.time) || /暗室|弱光|暗光|暗部很重/.test(r.category+' '+r.light),
    餐食:r => ['F01','F05','F12','F13','I15'].includes(r.id),
    婚纱:r => /婚纱/.test(r.wear) || r.id==='Q03',
    便装:r => /便装/.test(r.wear),
    雨中:r => r.weather === '雨中',
    雨后:r => r.weather === '雨后',
    雨具线索:r => r.weather === '雨具线索',
    纯景:r => r.role === '景物',
    白衣:(r,t) => /白衣|白色(上|外|无|服|长|短|衬|针)|白袖|白衬|白裙|白上衣|白色蕾丝|白色露肩/.test(t),
    逆光:(r,t) => /背光|逆光/.test(t)
  }
  const dictionary = [...new Set([...roles, ...times, ...Object.keys(special), ...Object.keys(aliases)])]
    .sort((a,b) => b.length-a.length)
  function words(query) {
    const raw = norm(query).split(/[\s，,、/]+/u).filter(Boolean)
    const result = []
    for (const s of raw) {
      let text=''
      function flush(){if(text){result.push(text);text=''}}
      for(let i=0; i<s.length;) {
        const key = dictionary.find(x=>s.startsWith(x,i))
        if (!key) {text+=s[i++];continue}
        flush()
        result.push(...(aliases[key] || key).split(' '))
        i+=key.length
      }
      flush()
    }
    return result
  }
  function search(rows, query, groups = {}) {
    const terms=words(query)
    return rows.filter(r=>{
      if (!Object.entries(groups).every(([k,v]) => !v || (k==='role' && v==='人像' ? special.人像(r) : r[k]===v))) return false
      const t=norm([r.id,r.site,r.title,r.author,r.wear,r.light,r.observation,r.framing,r.category,
                    r.keywords,r.check].join(' '))
      return terms.every(word=>{
        if (Object.hasOwn(special,word)) return special[word](r,t)
        if (roles.includes(word)) return r.role === word
        if (times.includes(word)) return r.time === word
        if (/^[a-z]\d{1,2}$/i.test(word)) return norm(r.id)===word[0]+word.slice(1).padStart(2,'0')
        return t.includes(word)
      })
    })
  }
  return {search,words,roles,times}
})()

if (typeof module!=='undefined' && module.exports) {
  function read(args) {
    const all=args.includes('--all')
    const long=args.includes('--full')
    const q=args.filter(x=>!['--full','--all'].includes(x)).join(' ').normalize('NFKC')
    const pairs=require('./japan/pairs.json')
    if (/^(?:对照|日本对照)(?:\s|$)/.test(q)||/^j\d{1,2}$/i.test(q)) {
      const words=q.replace(/^(日本)?对照/,'').trim().toLowerCase().split(/\s+/)
      const out=pairs.filter(p=>words.every(x=>/^j\d{1,2}$/.test(x)
        ? 'j'+x.slice(1).padStart(2,'0')===p.id.toLowerCase()
        : [p.author,p.title,p.check,p.source,p.limit].join(' ').toLowerCase().includes(x)))
      console.log('有图注的对照共 '+out.length+' 组。作者使用多种软件，不能换算滑杆。')
      for (const p of out) {
        console.log(p.id+' '+p.author+' · '+p.title+'\n'+p.source+'\n'+p.check+'\n'+p.limit+'\n'+p.url)
        if (long) {
          const a=require('./japan/measurements.json')[p.id]
          for (const [n,[u,v]] of Object.entries(a.regions)) {
            const [low,high]=a.deltaY[n]
            console.log(n+' '+u.y+' → '+v.y+'，移框变化范围 '+low+' 至 '+high+(low<=0&&high>=0?'，方向未定':''))
          }
        }
      }
      return
    }
    const frames=require('./field/frames.json')
    const found=lightStudy.search(frames,q)
    console.log('公开成片 '+found.length+' 张。仅读受光与取舍，读数不作参数。')
    if (!q) console.log('可以查 雨夜人像、夜晚便装双人、窗边、猫、餐食、F07 或 对照 伞。--full 显示位置读数，--all 列出全部。')
    for (const r of (all ? found : found.slice(0,10))) {
      console.log(r.id+' '+r.site+' · '+r.time+' · '+r.role+' · '+r.weather+'\n'+r.observation+'\n'+r.check)
      if (long) {
        const readings = require('./field/measurements.json')[r.id]
        console.log(r.framing+'\n'+r.limit+'\n'+r.figure+' '+r.url)
        for(const [name,v] of Object.entries(readings))
          console.log(name+' Y′ '+v.y+'，移框范围 '+v.yAtOnePixel.join(' 至 ')+'，P10/50/90 '+v.p10_50_90.join('/'))
      }
    }
    if (!all && found.length>10) console.log('先列前十张。可加上主题、时段或人物类型缩小范围。')
  }
  module.exports={...lightStudy,read}
  if (require.main===module) read(process.argv.slice(2))
}
