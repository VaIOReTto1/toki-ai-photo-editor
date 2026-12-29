'use strict'
// Read the same illustrations as the public tutorials. No network or image output.
const assert = require('node:assert/strict')
const { read, anchors, agreement } = require('../../sliders/read.cjs')
const { measure, coordinates } = require('../../sliders/measure.cjs')
const db = require('./sources.json')

function nearby(a, b, row) {
  const points = anchors(a, row, 4)
  const scores = []
  for (let dx = -2; dx <= 2; dx++) {
    for (let dy = -2; dy <= 2; dy++) {
      scores.push([agreement(points, b, dx, dy), dx, dy])
    }
  }
  scores.sort((p, q) => q[0] - p[0])
  assert.deepEqual(scores[0].slice(1), row.shift, row.id + ' changed position')
  assert(scores[0][0] > scores[1][0], 'Ambiguous alignment for ' + row.id)
  return scores.slice(0, 2).map(([v, x, y]) => [Number(v.toFixed(6)), x, y])
}

function changes(a, b, row, box, step) {
  let changed = 0
  const relative = []
  const [dx, dy] = row.shift
  for (const [x, y] of coordinates(row, box, step)) {
    const i = y * a.w + x
    const j = (y + dy) * b.w + x + dx
    if ([0, 1, 2].some(c => a.data[i * 3 + c] !== b.data[j * 3 + c])) changed++
    if (a.y[i] >= 24) relative.push(100 * (b.y[j] - a.y[i]) / a.y[i])
  }
  relative.sort((u, v) => u - v)
  return {
    changed, eligible: relative.length,
    relativeY: relative.length ? Number(relative[relative.length >> 1].toFixed(2)) : null
  }
}

async function run(folder, source) {
  const rows = []
  for (const row of db.trials) {
    if (source && !row.source.includes(source)) continue
    const [a, b] = await Promise.all(row.files.map(async name => {
      const frame = await read(folder, name)
      const ref = db.files[name]
      assert.equal(frame.sha256, ref.sha256, 'Image changed: ' + name)
      assert.deepEqual([frame.w, frame.h], ref.size)
      return frame
    }))
    const out = measure(a, b, row)
    out.nearby = nearby(a, b, row)
    out.grid.changed = changes(a, b, row, row.box, 4).changed
    if (row.kind === 'null') assert.equal(out.grid.changed, 0)
    if (row.id === 'groveCorner') {
      for (const [key, box] of Object.entries(row.patches)) {
        Object.assign(out.zones[key], changes(a, b, row, box, 2))
      }
    }
    rows.push(out)
  }
  return rows
}

module.exports = { run }
if (require.main === module) {
  const args = process.argv.slice(2)
  const check = args.at(-1) === '--check'
  if (check) args.pop()
  const [folder, source] = args
  assert(folder && args.length <= 2 && (!source || Object.hasOwn(db.sources, source)),
    'Usage: node measure.cjs folder [cake|denim|grove|plant] [--check]')
  run(folder, source).then(rows => {
    if (check) {
      const ids = new Set(rows.map(r => r.id))
      const saved = require('./measurements.json')
      // JSON serializes -0 as 0. Compare the stored form of each measurement.
      const normalized = JSON.parse(JSON.stringify(rows))
      assert.deepEqual(normalized, source ? saved.filter(r => ids.has(r.id)) : saved)
      console.log(rows.length + ' comparisons verified')
    } else {
      process.stdout.write('[\n' + rows.map(r => '  ' + JSON.stringify(r)).join(',\n') + '\n]\n')
    }
  }).catch(error => {
    console.error(error.message)
    process.exitCode = 1
  })
}
