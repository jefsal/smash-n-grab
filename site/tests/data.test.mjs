import test from 'node:test'
import assert from 'node:assert/strict'
import { decode, filter, defaults, stages } from '../src/data.ts'

const index = { start: Date.UTC(2024, 11, 31, 23) / 60000, count: 4, places: [[], [], []] }
const bytes = new Uint8Array([
  0, 0, 60, 0, 0, 0, 104, 1, 1, 0, 0, 0, 2, 0, 2, 0, 0, 1, 1, 0, 1, 1, 0, 0, 1, 0, 1, 0,
])
const data = decode(index, bytes.buffer)
test('minute deltas preserve ties and calendar boundaries', () => {
  assert.deepEqual([...data.year], [2024, 2025, 2025, 2025])
  assert.equal(data.minutes[3] - index.start, 420)
  assert.equal(data.kind[2], 0)
  assert.throws(() => decode(index, bytes.slice(1).buffer))
})
test('calendar selection retains context and counts unmapped reports', () => {
  const result = filter(data, { ...defaults, period: '2025' })
  assert.deepEqual([...result.years], [1, 3])
  assert.deepEqual([...result.counts], [1, 0, 2])
  assert.deepEqual(result.rows, [1, 2, 3])
})
test('vehicle, time and neighborhood intersect', () => {
  const result = filter(data, { ...defaults, time: 0, vehicle: 1, area: 1 })
  assert.deepEqual(result.rows, [2])
  assert.deepEqual([...result.years], [0, 1])
  assert.deepEqual(
    stages(data).map((frame) => frame.total),
    [0, 1, 4],
  )
})

test('rolling windows include the first day and exclude earlier reports', () => {
  const end = Date.UTC(2026, 0, 3) / 60000
  const gaps = new Uint16Array([0, 1440, 29 * 1440])
  const buffer = new Uint8Array(21)
  buffer.set(new Uint8Array(gaps.buffer))
  const sample = decode({ ...index, count: 3, start: end - 30 * 1440 }, buffer.buffer)
  assert.deepEqual(filter(sample, { ...defaults, period: 'month' }).rows, [1, 2])
  assert.equal(sample.recent, Date.UTC(2025, 0, 4) / 60000)
  assert.equal(sample.partial, true)
})
