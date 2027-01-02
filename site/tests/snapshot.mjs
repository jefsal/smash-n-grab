import { readFileSync } from 'node:fs'
import { gunzipSync } from 'node:zlib'
import assert from 'node:assert/strict'
import { decode, defaults, filter } from '../src/data.ts'

const unpack = (name) => gunzipSync(readFileSync('public/data/' + name + '.gz'))
const data = decode(JSON.parse(unpack('index')), Uint8Array.from(unpack('reports')).buffer)
for (const [filters, expected] of JSON.parse(readFileSync(0, 'utf8'))) {
  if (typeof filters.area === 'string') filters.area = data.areas.indexOf(filters.area)
  const result = filter(data, { ...defaults, ...filters })
  assert.equal(result.rows.length, expected, JSON.stringify(filters))
  console.log(filters, expected)
}
