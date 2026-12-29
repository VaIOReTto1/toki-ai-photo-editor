'use strict'
// Parse only anonymised, local answers. The report retains digests and aggregate counts.
const fs = require('node:fs')
const path = require('node:path')
const assert = require('node:assert/strict')
const {createHash} = require('node:crypto')
const {fromCode, format, parse} = require('../../../../../phone/meitu.cjs')

function form(src) {
  const key = path.basename(src)
  const match = /^([abc])(0[1-9]|10|11)\.txt$/.exec(key)
  assert(match, 'Unexpected answer file')
  const batch = Number(match[2]), bytes = fs.readFileSync(src)
  const lines = bytes.toString('utf8').trimEnd().split(/\r?\n/)
  assert.equal(lines.length, batch===11 ? 9 : 30, key)
  const result = []
  for (const [i, line] of lines.entries()) {
    const id = 30 * (batch - 1) + i + 1
    const parts = line.split('|')
    try {
      assert.equal(parts.length, 8)
      const [slot, wish, changes, warmth, colour, code, reason, fallback] = parts
      assert.equal(slot, String(id))
      for (const note of [wish, reason, fallback]) {
        assert(note.trim().length >= 4 && !/[;；:：]/u.test(note), note)
      }
      assert(/^[+-]?\d{1,3}(,[+-]?\d{1,3}){2}$/.test(changes), changes)
      const y = changes.split(',').map(Number)
      assert(y.every(x => Math.abs(x) <= 255))
      assert([warmth, colour].every(x => /^[+-]?1$|^0$/.test(x)))
      const words = code === '0' ? [] : code.split(' ')
      assert(words.length <= 5)
      assert(words.every(w => /^(?:[亮对曝高暗饱温调光氛清角补褪锐粒]|[红橙黄绿青蓝紫][相饱明])[+-][1-9]\d*$/.test(w)), code)
      const q = fromCode(code)
      assert.deepEqual(parse(format(q)), q)
      const fields = words.map(w => {
        const [key, n] = Object.entries(fromCode(w)).find(([, v]) => v)
        return [(n > 0 ? '+' : '-') + key, n]
      })
      assert.equal(fields.length, Object.values(q).filter(Boolean).length)
      result.push({id, y, c: [Number(warmth), Number(colour)], fields})
    } catch (e) {
      e.message = key + ' line for slot ' + id + ' ' + e.message
      throw e
    }
  }
  return {sha: createHash('sha256').update(bytes).digest('hex'), result}
}
if (require.main === module) {
  const files = process.argv.slice(2)
  const pipe = files[0] === '--json'
  if (pipe) files.shift()
  if (!files.length) throw Error('Supply local answer file names')
  for (const file of files) {
    const {sha, result} = form(file)
    if (pipe) console.log(JSON.stringify({file:path.basename(file),sha,result}))
    else console.log(path.basename(file), result.length, sha)
  }
}
module.exports = {form}
