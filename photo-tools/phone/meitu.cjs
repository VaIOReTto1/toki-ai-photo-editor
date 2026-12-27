'use strict'

// 输出顺序和字段名见 skills/film-room/美图秀秀.md。简码只用于编写实验。
const base = {
  亮:'亮度', 对:'对比度', 曝:'曝光', 高:'高光', 暗:'暗部', 饱:'饱和度', 温:'色温', 调:'色调',
  光:'光感', 氛:'氛围', 补:'智能补光', 褪:'褪色', 锐:'锐化', 清:'清晰度', 粒:'颗粒',
  散:'色散', 角:'暗角', 自:'自然光', 弱:'弱光', 逆:'逆光'
}
const split = {暖:'色调分离-高光-黄色', 冷:'色调分离-阴影-蓝色'}
const codes = new Map(Object.entries(base))
const baseCount = codes.size
for (const color of '红橙黄绿青蓝紫') {
  for (const [code, name] of Object.entries({相:'色相', 饱:'饱和度', 明:'明度'})) {
    codes.set(color + code, 'HSL-' + name + '-' + color + '色')
  }
}
for (const [code, name] of Object.entries(split)) codes.set(code, name)
const keys = Object.freeze([...codes.values()])

// 研究约定：整数 [-100,100]，纯强度 [0,100]。不是对各版本滑杆上下限的实机回读。
const intensity = new Set([
  '智能补光', '褪色', '锐化', '颗粒', '色散', '自然光', '弱光', '逆光', ...Object.values(split)
])

function normalize(dict) {
  if (!dict || typeof dict !== 'object' || ![Object.prototype, null].includes(Object.getPrototypeOf(dict))) {
    throw new TypeError('请提供单张照片的参数对象')
  }
  const full = Object.fromEntries(keys.map(name => [name, 0]))
  for (const name of Reflect.ownKeys(dict)) {
    if (!Object.hasOwn(full, name)) throw new TypeError('不支持的美图参数名')
    const {value} = Object.getOwnPropertyDescriptor(dict, name)
    const min = intensity.has(name) ? 0 : -100
    if (!Number.isInteger(value) || value < min || value > 100) {
      throw new RangeError(name + ' 应为 ' + min + ' 到 100 的整数')
    }
    full[name] = value === 0 ? 0 : value
  }
  return full
}

function format(dict) {
  const full = normalize(dict)
  return keys.filter((name, i) => i < baseCount || full[name] !== 0)
    .map(name => name + ' ' + (full[name] > 0 ? '+' : '') + full[name]).join('\n')
}

function decode(rows, compact) {
  const dict = Object.create(null)
  const pattern = compact ? /^(\p{Script=Han}{1,2})(0|[+-][1-9][0-9]*)$/u : /^(\S+) (0|[+-][1-9][0-9]*)$/u
  for (const [i, row] of rows.entries()) {
    const match = pattern.exec(row)
    const position = '第 ' + (i + 1) + (compact ? ' 项' : ' 行')
    if (!match) throw new SyntaxError(position + '格式错误')
    const name = compact ? codes.get(match[1]) : match[1]
    if (!keys.includes(name)) throw new SyntaxError(position + '参数名未受支持')
    if (Object.hasOwn(dict, name)) throw new SyntaxError(position + '重复设置了' + name)
    dict[name] = Number(match[2])
  }
  return normalize(dict)
}

// 接受单段稀疏样本。补零只用于研究记录，不假设再次导入会重置或累加。
function parse(text) {
  if (typeof text !== 'string') throw new TypeError('请提供美图参数文本')
  return decode(text.replace(/\r?\n$/, '').split(/\r?\n/), false)
}

function fromCode(str) {
  if (typeof str !== 'string') throw new TypeError('请提供实验简码')
  return str === '0' ? normalize({}) : decode(str.split(' '), true)
}

module.exports = {keys, normalize, format, parse, fromCode}

// node meitu.cjs [单份参数文本文件|-]，省略路径时读取标准输入。
if (require.main === module) {
  try {
    const args = process.argv.slice(2)
    if (args.length > 1) throw new Error('每次只能校验一份参数文本')
    const file = args.length === 0 || args[0] === '-' ? 0 : args[0]
    const text = require('node:fs').readFileSync(file, 'utf8')
    process.stdout.write(format(parse(text)))
  } catch (error) {
    console.error('参数校验失败，' + error.message)
    process.exitCode = 1
  }
}
