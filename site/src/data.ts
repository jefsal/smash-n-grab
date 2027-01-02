export type Place = [number, number, string]
export interface Index {
  count: number
  start: number
  areas: string[]
  descriptions: string[]
  places: Place[]
}
export interface Filters {
  period: string
  vehicle: number
  time: number
  area: number
}
export const defaults = { period: 'recent', vehicle: -1, time: -1, area: -1 }
export const month = new Intl.DateTimeFormat('en-US', { month: 'long', timeZone: 'UTC' })
export const date = (minute: number) => new Date(minute * 60000)
export const format = (n: number) => n.toLocaleString('en-US')
export function reports(n: number) {
  if (n === 1) return '1 report'
  return format(n) + ' reports'
}

async function unpack(file: string) {
  const response = await fetch('./data/' + file + '.gz')
  if (!response.ok || !response.body) throw Error(file)
  const stream = response.body.pipeThrough(new DecompressionStream('gzip'))
  return new Response(stream).arrayBuffer()
}
export async function load() {
  const [index, rows] = await Promise.all([unpack('index'), unpack('reports')])
  return decode(JSON.parse(new TextDecoder().decode(index)), rows)
}

// UTC arithmetic preserves local wall times across browser time zones
export function decode(index: Index, buffer: ArrayBuffer) {
  const n = index.count
  if (buffer.byteLength !== n * 7) throw Error('Invalid report size')
  const gaps = new Uint16Array(buffer, 0, n)
  const place = new Uint16Array(buffer, 2 * n, n)
  const area = new Uint8Array(buffer, 4 * n, n)
  const kind = new Uint8Array(buffer, 5 * n, n)
  const locked = new Uint8Array(buffer, 6 * n, n)
  const minutes = new Uint32Array(n)
  const year = new Uint16Array(n)
  const first = date(index.start).getUTCFullYear()
  let current = first
  let next = Date.UTC(first + 1, 0) / 60000
  let t = index.start
  for (let i = 0; i < n; i++) {
    t += gaps[i]
    minutes[i] = t
    if (t >= next) {
      current++
      next = Date.UTC(current + 1, 0) / 60000
    }
    year[i] = current
  }
  const end = date(t)
  const partial = end.getUTCMonth() !== 11 || end.getUTCDate() !== 31
  const last30 = (Math.floor(t / 1440) - 29) * 1440
  const anniversary = new Date(Date.UTC(current - 1, end.getUTCMonth(), end.getUTCDate() + 1))
  if (end.getUTCMonth() === 1 && end.getUTCDate() === 29) anniversary.setUTCDate(1)
  const recent = anniversary.getTime() / 60000
  return {
    ...index,
    place,
    area,
    kind,
    locked,
    minutes,
    year,
    first,
    last: current,
    end,
    last30,
    recent,
    partial,
  }
}
export type Data = ReturnType<typeof decode>

export function filter(d: Data, f: Filters) {
  const years = new Uint32Array(d.last - d.first + 1)
  const counts = new Uint32Array(d.places.length)
  const rows: number[] = []
  let start = 0
  let stop = Infinity
  if (f.period === 'recent') start = d.recent
  else if (f.period === 'month') start = d.last30
  else if (f.period !== 'all') {
    start = Date.UTC(+f.period, 0) / 60000
    stop = Date.UTC(+f.period + 1, 0) / 60000
  }
  for (let i = 0; i < d.count; i++) {
    if (f.vehicle >= 0 && f.vehicle !== d.locked[i]) continue
    if (f.area >= 0 && f.area !== d.area[i]) continue
    const minute = d.minutes[i]
    if (f.time >= 0 && Math.floor((minute % 1440) / 360) !== f.time) continue
    years[d.year[i] - d.first]++
    if (minute < start || minute >= stop) continue
    counts[d.place[i]]++
    rows.push(i)
  }
  return { years, counts, rows }
}
export type Result = ReturnType<typeof filter>

export function stages(d: Data) {
  const counts = new Uint32Array(d.places.length)
  let i = 0
  function through(stop: number) {
    while (i < d.count && d.minutes[i] < stop) counts[d.place[i++]]++
    return { counts: counts.slice(), total: i }
  }
  const frames = [through(Date.UTC(d.first, 1) / 60000)]
  for (let y = d.first; y <= d.last; y++) frames.push(through(Date.UTC(y + 1, 0) / 60000))
  return frames
}
