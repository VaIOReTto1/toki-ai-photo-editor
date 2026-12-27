'use strict'
const assert = require('node:assert/strict')
const test = require('node:test')
const {keys, normalize, format, parse, fromCode} = require('./meitu.cjs')

// 识别实验原文见「美图秀秀.md」。这些数值只用于解析测试。
const sliders = `亮度 +7
对比度 -4
曝光 +3
高光 -27
暗部 +19
饱和度 -9
色温 +6
色调 -5
光感 +11
氛围 +23
智能补光 +13
褪色 +8
锐化 +12
清晰度 +16
颗粒 +10
色散 +2
暗角 +17`
const lights = '自然光 +14\n弱光 +21\n逆光 +18'
const toning = '色调分离-高光-黄色 +17\n色调分离-阴影-蓝色 +29'
const hsl = `HSL-色相-红色 +13
HSL-饱和度-红色 -21
HSL-明度-红色 +16
HSL-色相-橙色 -10
HSL-饱和度-橙色 -14
HSL-明度-橙色 +7
HSL-色相-黄色 +12
HSL-饱和度-黄色 +4
HSL-明度-黄色 -2
HSL-色相-绿色 -17
HSL-饱和度-绿色 -32
HSL-明度-绿色 +23
HSL-色相-青色 -6
HSL-饱和度-青色 +3
HSL-明度-青色 +18
HSL-色相-蓝色 -11
HSL-饱和度-蓝色 -28
HSL-明度-蓝色 +19
HSL-色相-紫色 +5
HSL-饱和度-紫色 -23
HSL-明度-紫色 -3`
const all = [sliders, lights, hsl, toning].join('\n')

test('all 43 controls have fixed order and round-trip through text, codes and sparse objects', () => {
  const entries = all.split('\n').map(line => line.split(' '))
  const expected = Object.fromEntries(entries.map(([name, n]) => [name, Number(n)]))
  assert.equal(new Set(keys).size, 43)
  assert.deepEqual(keys, Object.keys(expected))
  assert.ok(Object.isFrozen(keys))
  const input = Object.freeze(Object.fromEntries(Object.entries(expected).reverse()))
  assert.deepEqual(Object.keys(normalize(input)), keys)
  assert.equal(format(input), all)
  assert.deepEqual(parse(all), expected)
  const code = '亮+7 对-4 曝+3 光+11 高-27 暗+19 氛+23 补+13 饱-9 温+6 调-5 褪+8 锐+12 清+16 粒+10 散+2 角+17 自+14 弱+21 逆+18 ' +
    '红相+13 红饱-21 红明+16 橙相-10 橙饱-14 橙明+7 黄相+12 黄饱+4 黄明-2 绿相-17 绿饱-32 绿明+23 ' +
    '青相-6 青饱+3 青明+18 蓝相-11 蓝饱-28 蓝明+19 紫相+5 紫饱-23 紫明-3 暖+17 冷+29'
  assert.deepEqual(fromCode(code), expected)
  assert.deepEqual(parse(format(fromCode(code))), expected)
})

test('phone samples include single groups, mixed controls, explicit zero and LF or CRLF', () => {
  const mixed = '高光 -27\n暗部 +19\n饱和度 -9\nHSL-饱和度-红色 -21\nHSL-色相-绿色 -17\nHSL-明度-蓝色 +19\n' + toning
  for (const [text, code] of [[lights, '自+14 弱+21 逆+18'], [toning, '暖+17 冷+29'],
    [mixed, '高-27 暗+19 饱-9 红饱-21 绿相-17 蓝明+19 暖+17 冷+29'], ['对比度 -4\n亮度 0', '对-4']]) {
    for (const ending of ['\n', '\r\n']) {
      const block = text.replaceAll('\n', ending)
      assert.deepEqual(parse(block), fromCode(code))
      assert.deepEqual(parse(block + ending), fromCode(code))
    }
  }
  assert.equal(format(parse(sliders)), sliders + '\n自然光 0\n弱光 0\n逆光 0')
  assert.equal(format(parse(mixed)).split('\n').length, 25)
  assert.ok(format(parse(mixed)).endsWith(mixed.slice(mixed.indexOf('HSL-'))))
})

test('neutral output includes exactly the 20 basic controls, with no optional zeroes', () => {
  const blank = normalize({})
  assert.deepEqual(Object.values(blank), Array(43).fill(0))
  assert.deepEqual(fromCode('0'), blank)
  assert.deepEqual(normalize({亮度:-0}), blank)
  assert.deepEqual(parse('HSL-色相-紫色 0\n色调分离-阴影-蓝色 0'), blank)
  assert.equal(format(blank), keys.slice(0, 20).map(k => k + ' 0').join('\n'))
  assert.deepEqual(parse(format(blank)), blank)
  assert.deepEqual(normalize(Object.assign(Object.create(null), {亮度:7})), fromCode('亮+7'))
})

test('research bounds apply uniformly on all paths, with ten nonnegative controls', () => {
  const positive = new Set(['智能补光','褪色','锐化','颗粒','色散','自然光','弱光','逆光',
    '色调分离-高光-黄色','色调分离-阴影-蓝色'])
  for (const name of keys) {
    const min = positive.has(name) ? 0 : -100
    for (const n of [min, 100]) assert.equal(parse(format({[name]:n}))[name], n)
    for (const n of [min - 1, 101]) {
      assert.throws(() => normalize({[name]:n}), RangeError)
      assert.throws(() => parse(name + ' ' + (n > 0 ? '+' : '') + n), RangeError)
    }
  }
  for (const value of [1.5, '1', true, null, undefined, NaN, Infinity, -Infinity, 3n, {}, []]) {
    assert.throws(() => format({亮度:value}), RangeError)
  }
})

test('reject unverified names, disguised keys and repeated settings without partial recovery', () => {
  for (const name of ['阴影','自然饱和度','AI曝光','AI光影-氛围光','局部调色-智能选区-背景-亮度','一键去灰',
    '滤镜-栗山','裁剪比例','RGB曲线','HSL-色相-粉色','HSL-色相-洋红色','HSL-红色-色相','HSL–明度–绿色',
    '色调分离-暗部-蓝色','色调分离-高光-橙色','亮\u200b度','亮度\u0000','__proto__','toString']) {
    assert.throws(() => normalize({[name]:1}))
    assert.throws(() => parse(sliders + '\n' + name + ' +1'))
  }
  for (const dict of [null, undefined, [], 0, '', new Map(), Object.create({亮度:3}),
    {[Symbol('亮度')]:1}, Object.defineProperty({}, 'AI曝光', {value:1}), {get 亮度() {return 1}}]) {
    assert.throws(() => normalize(dict))
  }
  for (const name of keys) assert.throws(() => parse(name + ' 0\n' + name + ' +1'), /重复/)
})

test('strict separators, ASCII signs and canonical integers only', () => {
  for (const text of [null, [], '', '0', '亮度', '亮度+1', '亮度  +1', ' 亮度 +1', '亮度 +1 ', '亮度\t+1',
    '\ufeff亮度 +1', '亮度 +1\r', '亮度 +1\n\n', '亮度 +1\r\n\r\n', '\n亮度 +1', '亮度 +1\n\n暗部 +3',
    '亮度 +1\u2028', '亮度 +1\u202e', '亮度 +1\x00', '亮度 +1 暗部 +3', '暗部 -1（可选）', 'RGB曲线\n(0,10)',
    '裁剪比例 4:5', '亮度 1', '亮度 +0', '亮度 -0', '亮度 00', '亮度 +01', '亮度 +1.0', '亮度 +1e1',
    '亮度 +Infinity', '亮度 ＋1', '亮度 −1', '亮度 +１', '亮度 +1\n# 说明']) assert.throws(() => parse(text))
  for (const code of [0, null, '', '0 亮+1', '亮1', '亮+01', '亮+0', '亮-0', '明+3', '亮+4 亮-3', '暖0 暖+1',
    '亮+4  清+5', '亮+4\t清+5', '亮+4\n', ' 亮+4', '亮+3 ', '亮+2.5', '冷-1', '补-3', '蓝饱-101',
    '粉相+1', '洋红相+2', 'AI曝+3', '亮度+5', '暗\u200b+1']) assert.throws(() => fromCode(code))
})

test('CLI emits one complete block on success and no partial output on failure', () => {
  // Simulate file and stdin reads in memory, including on runners without child process pipes.
  const source = require('node:fs').readFileSync(require.resolve('./meitu.cjs'), 'utf8')
  function cli(input, ...args) {
    const result = {stdout:'', stderr:'', reads:[]}
    const proc = {argv:['node', 'meitu.cjs', ...args], exitCode:0, stdout:{write(s) {result.stdout += s}}}
    const main = {}
    function load(id) {
      assert.equal(id, 'node:fs')
      return {readFileSync(path, encoding) {
        result.reads.push([path, encoding])
        return input
      }}
    }
    load.main = main
    require('node:vm').runInNewContext(source, {process:proc, require:load, module:main,
      console:{error(s) {result.stderr += s}}})
    return {...result, status:proc.exitCode}
  }
  for (const args of [[], ['-'], ['单张.txt']]) {
    const result = cli('高光 -27\r\n暗部 +19\r\n', ...args)
    assert.equal(result.status, 0)
    assert.deepEqual(result.reads, [[args[0] === '单张.txt' ? '单张.txt' : 0, 'utf8']])
    assert.equal(result.stderr, '')
    assert.equal(result.stdout, format({高光:-27, 暗部:19}))
  }
  for (const result of [cli(sliders + '\nAI曝光 +1'), cli('亮度 +5\n亮度 +8', '单张.txt'), cli(sliders, '-', '-')]) {
    assert.equal(result.status, 1)
    assert.equal(result.stdout, '')
    assert.match(result.stderr, /校验失败/)
  }
})
