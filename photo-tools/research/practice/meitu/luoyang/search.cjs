'use strict'

// The same predicates power the offline guide and the film-room command.
// A visitor in a wide view never counts as a posed portrait.
const luoyangGuide = (() => {
  const portraits = ['单人', '双人', '多人']
  const roles = ['人像', ...portraits, '纪实', '背影', '剪影', '环境', '景物']
  const times = ['白天', '入暮', '蓝调', '夜晚', '室内']
  const normal = x => String(x ?? '').normalize('NFKC').toLowerCase()
  const aliases = {
    夜景: '夜晚', 夜色: '夜晚', 夜游: '夜晚', 白昼: '白天', 夜里: '夜晚', 晚上: '夜晚', 夜间: '夜晚', 白日: '白天', 日间: '白天',
    暮色: '暮光', 傍晚: '暮光', 黄昏: '暮光', 侧逆光: '逆光',
    便服: '便装', 日常: '便装', 合拍: '合照', 单人照: '单人', 双人照: '双人', 多人照: '多人', 风景: '景物', 景物照: '景物', 近照: '近景', 夜拍: '夜晚', 纯风景: '景物', 全身照: '全身', 汉服照: '汉服', 现代: '便装', 景色: '景物', 合影: '合照', 小组: '多人',
    人物: '人像', 两人: '双人', 个人: '单人', 群照: '多人', 老君山景区: '老君山',
    国花园: '中国国花园', 祠院: '古刹', 山景: '山岳', 书店: '书店与展陈', 隋唐植物园: '植物园', 花园: '园林', 婚礼: '婚服'
  }
  const sites = [
    '洛阳民俗博物馆','民俗博物馆','洛阳博物馆','周公庙','洛阳老街','洛阳老城夜市','洛邑古城','中国国花园','王城公园','洛浦公园',
    '上阳宫文化园','白马寺','龙门石窟','应天门','明堂','天堂','龙门','九洲池','十字街',
    '丽景门','老君山','植物园','洛河','老街','上阳宫','关林','玄奘故里','定鼎门','大河荟'
  ]
  // Split only if every character belongs to a known phrase. A place name
  // such as 洛邑古城 is one term, even though 古城 is also a category.
  const vocabulary = [...new Set([
    ...sites, ...roles, ...times, ...Object.keys(aliases),
    '便装','汉服','古装','婚服','旗袍','混合','古装与婚服','活动服饰','晴天','雨天','雪天',
    '暮光','古城','古刹','园林','风光','纯景','合照','近景','半身','全身','侧脸',
    '街景','水边','滨水','石壁','红墙','晴天','牡丹','花丛','红衣','白衣','门洞','雪地','暗处','提灯','廊檐','舞台','活动','排除活动','有读数','灯笼','逆光','树荫','花下','山岳','石窟','博物馆'
  ])].sort((a,b) => b.length-a.length)
  function termsOf(q) {
    let tail = q
    if (tail.startsWith('洛阳') && !sites.some(s => tail.startsWith(s))) tail = tail.slice(2)
    const parts = []
    while (tail) {
      const word = vocabulary.find(w => tail.startsWith(w))
      if (!word) return [q]
      parts.push(word)
      tail = tail.slice(word.length)
    }
    return parts
  }
  function matches(row, q) {
    const term = aliases[q] || q
    if (term === '活动') return !!row.event
    if (term === '排除活动') return !row.event
    if (sites.includes(term)) return row.site.includes(term)
    if (term === '人像') return portraits.includes(row.role)
    if (term === '合照') return ['双人', '多人'].includes(row.role)
    if (term === '暮光') return ['入暮', '蓝调'].includes(row.time)
    if (term === '古装与婚服') return ['汉服', '古装', '婚服'].includes(row.wear)
    if (term === '有读数') return !!row.measured
    if (roles.includes(term)) return term === row.role
    if (times.includes(term)) return term === row.time
    if (['便装','混合','游客','旗袍','活动服饰','婚服','汉服','古装','长衣'].includes(term))
      return term === row.wear
    if (/^[a-z]{1,2}\d{2}$/.test(term)) return term === normal(row.id)
    const text = [row.site, row.category, row.light, row.subject, row.observation, row.wear, row.role, row.event]
      .map(normal).join(' ')
    if (term === '街景') return ['古城与水巷', '城门与市井', '未细分街景'].includes(row.category)
    if (term === '水边') return /水边|水面|水岸|河岸|倒影|滨水/.test(text)
    if (term === '古城') return ['古城与水巷', '城门与市井'].includes(row.category)
    if (term === '古刹') return row.category === '古刹与祠院'
    if (term === '书店与展陈') return row.category === term
    if (term === '晴天') return /晴|直射|日照|斜射阳光/.test(row.light) && row.time === '白天'
    if (['雨','下雨','雨天'].includes(term)) return /雨天|阴雨|雨中|雨后|雨雾|白雨衣|雨伞|雨景/.test(text)
    if (term === '雪天') return /雪|冰挂/.test(text)
    if (term === '纯景' || term === '风光') return row.role === '景物'
    return text.includes(term)
  }
  function query(source, text = '', filters = {}) {
    const terms = normal(text).split(/[\s,，+、]+/u).filter(Boolean).flatMap(termsOf)
    return source.filter(row =>
      Object.entries(filters).every(([k, val]) => !val || (k === 'category' ? row.category === val :
        k === 'wear' && val === '无' ? row.wear === val : matches(row, val))) &&
      terms.every(term => matches(row, term)))
  }
  // Compare independent one-pixel moves. A sign is stable only when all
  // possible differences of the rounded per-frame ranges have the same sign.
  function compare(a,b) {
    const values = [a.y-b.y, a.yAtOnePixel[0]-b.yAtOnePixel[1], a.yAtOnePixel[1]-b.yAtOnePixel[0]]
    if (!values.every(Number.isFinite)) throw new Error('缺少区域亮度读数')
    const [gap,low,high] = values.map(n => Math.round(n*100)/100)
    return {gap,low,high,brighter: low > 0 ? 1 : high < 0 ? 2 : 0}
  }
  function read(args) {
    const all = args.includes('--full')
    const search = args.filter(a => a !== '--full').join(' ')
    const repo = require('./frames.json')
    const measures = require('./measurements.json')
    const rows = query(repo.map(item => ({ ...item, measured: !!measures[item.id] })), search)
    if (!rows.length) {
      console.log('没有匹配。可分开查询地点、时段、服饰或人物类型。室内及活动另核。')
      return
    }
    console.log('洛阳公开实拍共匹配 ' + rows.length + ' 个图件。读数只描述网页预览，不作美图参数换算。')
    for (const item of rows.slice(0, all ? rows.length : 8)) {
      const {id, site, time, role, wear, light, observation, check, figure, url, image, limit} = item
      console.log('\n' + [id, site, time, role, wear === '无' ? '' : wear].filter(Boolean).join(' · '))
      console.log(light + '\n' + observation + '\n' + check)
      if (all && ['双人','多人'].includes(item.role)) {
        const { note, pair } = require('./groups.json')[id]
        console.log('合照复核　' + note)
        if (pair.length) {
          const { low, high, brighter } = compare(...pair.map(k => measures[id][k]))
          console.log(pair.join(' 减 ') + '，移框后的 Y′ 差 ' + low + ' 至 ' + high +
            (brighter ? '。' : '。明暗顺序对选点敏感。'))
        }
      }
      if (item.event) console.log('活动记录 · ' + item.event)
      if (limit) console.log(limit)
      console.log(figure + '  ' + url)
      if (all) {
        if (measures[id]) console.log('Y′ 均值　' + Object.entries(measures[id]).map(([s,m]) => s + ' ' + m.y).join('　'))
        console.log(image)
      }
    }
    if (!all && rows.length > 8) console.log('\n显示前 8 条，加 --full 可看全部、单图地址和分区读数。')
  }
  return { query, read, roles, times, portraits, compare }
})()
if (typeof module === 'object' && module.exports) {
  module.exports = luoyangGuide
  if (require.main === module) luoyangGuide.read(process.argv.slice(2))
}
