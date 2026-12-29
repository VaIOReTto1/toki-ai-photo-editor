'use strict'

const frames = require('./frames.json')
const groups = require('./groups.json')
const regions = require('./measurements.json')
const { compare, query, times } = require('./search.cjs')

// Choose two regions on distinct people, not the brightest and darkest
// arbitrary object in the photograph.
function inspect(row) {
  const { pair, note } = groups[row.id]
  const comparison = pair.length ? compare(...pair.map(k => regions[row.id][k])) : null
  return { row, note, pair, comparison }
}
const cases = query(frames, '合照').map(inspect)
const selected = cases.filter(x => x.comparison)
const uncertain = selected.filter(x => !x.comparison.brighter)
const signed = v => (v > 0 ? '+' : '') + v.toFixed(2).replace('-', '−')

function render() {
  const lines = [
    '# 合照中怎样判断两张脸的受光', '',
    '[检索用法](README.md) · [昼夜速查](chapters.md) · [全部图件](index.md)', '',
    '共 ' + cases.length + ' 张双人或多人照，含活动合影。' + selected.length + ' 张选到两处，其中 ' +
      uncertain.length + ' 张在小范围移框后无法确认明暗顺序。另 ' + (cases.length-selected.length) + ' 张缺两处可比的面部框，另看动作、衣物和环境。', '',
    '按画面挑两位不同人物的面部小框，优先看相邻、前后排或受光有差别的位置。多人照的其他人仍需逐个看。数值只描述所选位置，有些框还会带到妆容、头发、唇边或背景。', '',
    '用前框的平均 Y′ 减后框，正值说明前框较亮。两个框各自向周围移动一个像素，含原位共 9 × 9 种组合。范围包含 0 时，亮暗顺序对选点敏感。范围全在同侧，也不能据此要求调整。衣服和脸的自然差异应保留。', '',
    '## 先看三个容易判断错的例子', '',
    '- C50 与 P01 都是夜间双人。前一张移动一像素就不能确定谁亮，后一张左边仍然亮。别用统一的合影提亮量。',
    '- C33 和 G06 都只有约 4 至 5 的差。C33 的移框范围跨过零，G06 没有。差几格就算安全，这样的统一门槛没有依据。',
    '- P03 与 P04 来自同一篇游记。先看前后排和中间位置，别把一件常见的银色外套当作固定的测光基准。', ''
  ]
  for (const slot of times) {
    const rows = cases.filter(x => x.row.time === slot)
    if (!rows.length) continue
    lines.push('## ' + slot, '', '| 实拍与出处 | 依次比较 | Y′ 差与移框范围 | 看片顺序 |', '|---|---|---|---|')
    for (const {row, note, pair, comparison: c} of rows) {
      const value = c ? signed(c.gap) + '〔' + signed(c.low) + ' 至 ' + signed(c.high) + '〕' +
        (c.brighter ? '' : ' 顺序不确定') : '—'
      const name = '['+row.id+']('+row.image+') ['+row.site+']('+row.url+')' + (row.event ? ' · ' + row.event : '')
      lines.push('| '+[name, pair.join(' → ') || '未选双脸', value, note].join(' | ')+' |')
    }
    lines.push('')
  }
  return lines.join('\n')
}

module.exports = { cases, selected, uncertain, render }
if (require.main === module) process.stdout.write(render())
