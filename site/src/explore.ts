import { date, defaults, filter, format, month, reports, type Data, type Result } from './data'
import { dotSize, draw, map, onPick, phone, reduced } from './map'
import { $, dismiss, pin } from './overlays'

const period = $<HTMLSelectElement>('#period')
const area = $<HTMLSelectElement>('#area')
const vehicle = $<HTMLSelectElement>('#vehicle')
const time = $<HTMLSelectElement>('#time')
const input = $<HTMLInputElement>('input')
const details = $('#details')
const history = $('#history')
const bars = $('#bars')
let d: Data
let result: Result
let selected = 0
let lastSelection = 0

export function chart(years: Uint32Array, visible = years.length, chosen = d.last) {
  const peak = Math.max(...years)
  history.style.setProperty('--years', String(years.length))
  bars.replaceChildren()
  for (let i = 0; i < years.length; i++) {
    const year = d.first + i
    const button = document.createElement('button')
    button.setAttribute('aria-label', year + ', ' + reports(years[i]))
    button.setAttribute('aria-pressed', String(year === chosen))
    button.title = year + ' · ' + reports(years[i])
    button.style.setProperty('--offset', String(years.length - 1 - i))
    if (i >= visible) button.style.visibility = 'hidden'
    const label = document.createElement('span')
    if ((years[i] === peak && peak) || year === d.last || year === chosen)
      label.textContent = format(years[i])
    if (year === d.last && d.partial) {
      label.textContent = format(years[i]) + ' YTD'
    }
    const bar = document.createElement('i')
    if (years[i]) bar.style.height = Math.max(3, (64 * years[i]) / peak) + 'px'
    button.append(label, bar, String(year))
    button.onclick = () => {
      period.value = String(year)
      update()
      if (phone.matches) dismiss()
      else bars.querySelectorAll('button')[i].focus({ preventScroll: true })
    }
    bars.append(button)
  }
  history.querySelector('.toggle')!.textContent = d.first + ' to ' + d.last
}

const day = new Intl.DateTimeFormat('en-US', { month: 'short', day: 'numeric', timeZone: 'UTC' })
const clock = new Intl.DateTimeFormat('en-US', {
  hour: 'numeric',
  minute: '2-digit',
  timeZone: 'UTC',
})
const amounts: Record<string, string> = {
  '>$950': 'Over $950',
  '$200-$950': '$200 to $950',
  '$50-$200': '$50 to $200',
  '<$50': 'Under $50',
  Grand: 'Grand theft',
  Petty: 'Petty theft',
  'Att.': 'Attempt',
}
function row(...values: string[]) {
  const line = document.createElement('span')
  line.className = 'row'
  for (const value of values) {
    const cell = document.createElement('span')
    cell.textContent = value
    line.append(cell)
  }
  return line
}
function report(i: number) {
  const t = date(d.minutes[i])
  let label = day.format(t)
  if (period.value === 'all' || (period.value === 'recent' && t.getUTCFullYear() !== d.last))
    label += ' ’' + String(t.getUTCFullYear()).slice(-2)
  const kind = d.descriptions[d.kind[i]].split(', ').at(-1)!
  return row(label, clock.format(t).toLowerCase(), amounts[kind] || kind)
}
function show(id: number) {
  selected = id
  draw(result.counts, 'recent', id)
  if (id) lastSelection = id
  else id = lastSelection
  $('#earlier').removeAttribute('tabindex')
  $('#earlier').scrollTop = 0
  if (!id) return
  const ids = result.rows.filter((i) => d.place[i] === id).reverse()
  $('#details b').textContent = d.places[id][2].replace(' & ', ' and ')
  $('#details .toggle').setAttribute(
    'aria-label',
    'Recent reports at ' + $('#details b').textContent,
  )
  $('#latest').replaceChildren()
  if (ids.length) $('#latest').append(report(ids[0]))
  else $('#latest').textContent = 'No reports match these filters'
  $('#recent').textContent =
    reports(ids.filter((i) => d.minutes[i] >= d.last30).length) + ' in the last 30 days'
  showEarlier(ids)
}

function showEarlier(ids: number[]) {
  const earlier = $('#earlier')
  details.ontransitionend = null
  earlier.replaceChildren()
  if (ids.length <= 1) return
  earlier.append(row('Earlier', 'Time', 'Value stolen'))
  for (const i of ids.slice(1, 5)) earlier.append(report(i))
  if (ids.length > 5) {
    const all = document.createElement('button')
    all.textContent = 'Show all ' + reports(ids.length)
    all.onclick = () => {
      details.classList.add('pinned')
      all.hidden = true
      for (const i of ids.slice(5)) earlier.append(report(i))
      earlier.tabIndex = 0
      earlier.focus({ preventScroll: true })
    }
    earlier.append(all)
    details.ontransitionend = () => {
      if (details.classList.contains('open') || !all.hidden) return
      while (all.nextSibling) all.nextSibling.remove()
      all.hidden = false
      earlier.removeAttribute('tabindex')
    }
  }
}
function range() {
  if (period.value === 'recent') {
    const start = date(d.recent)
    if (start.getUTCDate() !== 1)
      return (
        day.format(start) + ' ' + start.getUTCFullYear() + ' to ' + day.format(d.end) + ' ' + d.last
      )
    let label = month.format(start)
    if (start.getUTCFullYear() !== d.last) label += ' ' + start.getUTCFullYear()
    return label + ' to ' + month.format(d.end) + ' ' + d.last
  }
  if (period.value === 'month')
    return day.format(date(d.last30)) + ' to ' + day.format(d.end) + ' ' + d.last
  if (period.value === 'all') return d.first + ' to ' + d.last
  return period.value
}
export function update() {
  const f = { period: period.value, vehicle: +vehicle.value, time: +time.value, area: +area.value }
  result = filter(d, f)
  for (const control of [period, vehicle, time, area]) {
    control.parentElement!.classList.toggle(
      'changed',
      control.value !== String(defaults[control.id as keyof typeof defaults]),
    )
  }
  $('#total').textContent = format(result.rows.length)
  $('#range').textContent = ' reports, ' + range()
  if (result.rows.length === 1) $('#range').textContent = ' report, ' + range()
  $('#mobileFilter').textContent = period.selectedOptions[0].text
  note(
    'Police reports, not all break-ins. ' +
      format(result.counts[0]) +
      ' without a mapped location.',
    ' Dots mark the nearest intersection or block.',
  )
  chart(result.years, undefined, Number(period.value) || d.last)
  show(selected)
  legend()
  suggestions()
}

function legend() {
  const key = $('#key')
  key.replaceChildren()
  const max = result.counts.subarray(1).reduce((a, b) => Math.max(a, b), 0)
  let middle = 10
  if (max > 200) middle = 100
  for (const n of new Set([1, Math.min(middle, max), max])) {
    if (!max) break
    const dot = document.createElement('i')
    dot.style.width = Math.min(48, 2 * dotSize(n)) + 'px'
    key.append(dot, format(n))
  }
  if (max) key.append(' reports')
}
function suggestions() {
  const list = $('#suggestions')
  list.replaceChildren()
  const words = input.value
    .trim()
    .toLowerCase()
    .split(/\s+/)
    .filter((w) => w !== 'and' && w !== '&')
  if (!words[0]) return
  const matches = d.places
    .map(([, , name], id) => ({ name, id }))
    .filter(({ name }) => words.every((w) => name.toLowerCase().includes(w)))
  matches.sort((a, b) => result.counts[b.id] - result.counts[a.id])
  if (!matches.length) list.textContent = 'No matching locations'
  for (const { id, name } of matches.slice(0, 5)) {
    const button = document.createElement('button')
    button.textContent = name + ' · ' + format(result.counts[id])
    button.onclick = () => {
      const [lon, lat] = d.places[id]
      input.value = ''
      list.replaceChildren()
      dismiss()
      show(id)
      pin(details)
      map.flyTo({ center: [lon, lat], zoom: 14, animate: !reduced.matches })
    }
    list.append(button)
  }
}
export function setup(data: Data) {
  d = data
  period.add(new Option('Last 12 months', 'recent'))
  period.add(new Option('Last 30 days', 'month'))
  for (let y = d.last; y >= d.first; y--) period.add(new Option(String(y)))
  period.add(new Option('All years', 'all'))
  d.areas.forEach((name, i) => area.add(new Option(name, String(i))))
  $('#fields').onchange = (event) => {
    if (event.target instanceof HTMLSelectElement) update()
  }
  input.oninput = suggestions
  input.onkeydown = (event) => {
    if (event.key === 'Enter')
      document.querySelector<HTMLButtonElement>('#suggestions button')?.click()
  }
  const initial = filter(d, defaults)
  selected = d.places.findIndex((p, i) => p[2] === 'Post St & Stockton St' && initial.counts[i] > 0)
  if (selected < 0) selected = initial.counts.indexOf(Math.max(...initial.counts.subarray(1)), 1)
  onPick((id) => {
    dismiss()
    show(id)
    if (id) pin(details)
  })
  $('#zoom button').onclick = () => map.zoomIn({ animate: !reduced.matches })
  $('#zoom button:last-child').onclick = () => map.zoomOut({ animate: !reduced.matches })
}

export function note(text: string, extra: string) {
  const more = document.createElement('span')
  more.className = 'desktop'
  more.textContent = extra
  $('#note').replaceChildren(text, more)
}
