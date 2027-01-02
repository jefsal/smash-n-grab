import { Map as GLMap, MercatorCoordinate, type StyleSpecification } from 'maplibre-gl'
import 'maplibre-gl/dist/maplibre-gl.css'
import type { Place } from './data'

export const phone = matchMedia('(max-width: 700px)')
export const reduced = matchMedia('(prefers-reduced-motion: reduce)')
const roads: [string, number, string, number][] = [
  ['minor', 10.9, '#262626', 0.7],
  ['tertiary', 10.5, '#2b2b2b', 0.9],
  ['secondary', 9.9, '#303030', 1.1],
  ['primary', 9, '#353535', 1.4],
  ['trunk', 8, '#3b3b3b', 1.7],
  ['motorway', 8, '#424242', 2],
]
const style: StyleSpecification = {
  version: 8,
  sources: { osm: { type: 'vector', url: 'https://tiles.openfreemap.org/planet' } },
  layers: [
    { id: 'land', type: 'background', paint: { 'background-color': '#171717' } },
    {
      id: 'park',
      type: 'fill',
      source: 'osm',
      'source-layer': 'park',
      paint: { 'fill-color': '#1b1b1b' },
    },
    {
      id: 'grass',
      type: 'fill',
      source: 'osm',
      'source-layer': 'landcover',
      filter: ['in', 'class', 'wood', 'grass'],
      paint: { 'fill-color': '#1b1b1b' },
    },
    {
      id: 'water',
      type: 'fill',
      source: 'osm',
      'source-layer': 'water',
      paint: { 'fill-color': '#0a0a0a', 'fill-outline-color': '#424242' },
    },
  ],
}
for (const [id, z, color, w] of roads)
  style.layers.push({
    id,
    type: 'line',
    source: 'osm',
    'source-layer': 'transportation',
    minzoom: z,
    filter: ['all', ['==', 'class', id], ['!=', 'brunnel', 'tunnel']],
    paint: {
      'line-color': color,
      'line-width': [
        'interpolate',
        ['exponential', Math.SQRT2],
        ['zoom'],
        10.98,
        w * 1.1,
        12.7,
        w * 2,
        17,
        w * 8,
      ],
    },
  })

const mix = (a: number, b: number, t: number) => a + (b - a) * t
const world = (lon: number, lat: number) => MercatorCoordinate.fromLngLat([lon, lat])
function camera(p: number) {
  const w = innerWidth,
    h = innerHeight
  const t = Math.min(1, p * 2)
  let z = mix(9.55, 11.15, t * 2)
  if (t > 0.5) z = mix(11.15, 12.7, t * 2 - 1)
  let x = (mix(860, 800, t * 2) * w) / 1440
  if (t > 0.5) x = (mix(800, 720, t * 2 - 1) * w) / 1440
  let y = (mix(420, 412, t) * h) / 900
  z += Math.log2(Math.min(w / 1440, h / 900))
  if (phone.matches) {
    x = (mix(250, 195, t) * w) / 390
    y = (mix(310, 318, t) * h) / 844
    z = mix(9.2, 11.72, t) + Math.log2(Math.min(w / 390, h / 844))
  }
  const center = world(mix(-122.44, -122.437, t), mix(37.765, 37.762, t))
  // reference frames use a 256 pixel world at zoom zero
  center.x += (w / 2 - x) / (256 * 2 ** z)
  center.y += (h / 2 - y) / (256 * 2 ** z)
  return { center: center.toLngLat(), zoom: z }
}

export const home = () => camera(0.5)

export const map = new GLMap({
  container: 'map',
  pixelRatio: devicePixelRatio / 2,
  style,
  ...camera(0),
  attributionControl: false,
  dragRotate: false,
  pitchWithRotate: false,
  touchPitch: false,
  keyboard: false,
  scrollZoom: false,
  doubleClickZoom: false,
  boxZoom: false,
  fadeDuration: 0,
  renderWorldCopies: false,
  maxZoom: 18,
})
map.touchZoomRotate.disableRotation()
map.getCanvas().tabIndex = -1
const canvas = document.querySelector('canvas#dots')!
const ctx = (canvas as HTMLCanvasElement).getContext('2d')!
let points: MercatorCoordinate[] = []
let counts = new Uint32Array(0) as Uint32Array
let selected = 0
let mode = 'recent'
let density = 0
let sparse = 0
export let interactive = false
let baseZoom = camera(0.5).zoom
let lastCamera = -1
let storyStep = 0.5
const thin = document.querySelector<HTMLElement>('#thin')!
export let stretch = 0

function stretched(step: number) {
  const { center, zoom } = camera(step)
  return { center, zoom: zoom - stretch }
}
// pulls the camera back from the city, in zoom levels
export function setStretch(value: number) {
  if (reduced.matches) value = 0
  if (value === stretch) return
  stretch = value
  map.jumpTo(stretched(storyStep))
  // the cached dots were drawn without any stretch
  thin.style.transform = `scale(${2 ** -stretch})`
  if (!interactive) paint()
}
// keeps the camera where it is and lets normal zooming take over
export function dropStretch() {
  stretch = 0
  thin.style.transform = ''
}

export function setCamera(p: number, active: boolean, force = false) {
  interactive = active
  const step = Math.min(0.5, p)
  storyStep = step
  if (force) baseZoom = camera(0.5).zoom
  if (force || step !== lastCamera || (!active && map.isMoving())) {
    map.stop()
    map.jumpTo(stretched(step))
    lastCamera = step
  }
  if (active) lastCamera = -1
}

export function setPlaces(places: Place[]) {
  points = places.map(([x, y]) => world(x, y))
}
export function draw(values: Uint32Array, stage: string, id = 0) {
  counts = values
  mode = stage
  let total = 0
  for (let i = 1; i < values.length; i++) total += values[i]
  // 0 for a typical year now, 1 for the full history
  density = between(total, 3500, 370000)
  // 1 for a month or less, 0 for the busiest years
  sparse = 1 - between(total, 300, 30000)
  selected = id
  paint()
}

function projection() {
  const c = MercatorCoordinate.fromLngLat(map.getCenter())
  const size = 256 * 2 ** map.getZoom()
  return (point: MercatorCoordinate) => [
    (point.x - c.x) * size + innerWidth / 2,
    (point.y - c.y) * size + innerHeight / 2,
  ]
}
function between(total: number, low: number, high: number) {
  return Math.max(0, Math.min(1, Math.log(total / low) / Math.log(high / low)))
}
export function dotSize(n: number) {
  // busier selections get smaller, fainter dots so the streets stay visible
  const scale = 1.55 * 0.155 ** density
  // keeps a single report easy to see without inflating the big dots
  const floor = 6 * sparse
  let r = Math.sqrt(scale ** 2 * n + floor) + 0.29 * density
  if (mode === 'jan') r = Math.sqrt(2.1 ** 2 * n + 4)
  if (phone.matches) r *= 0.72
  return Math.max(0.55, r)
}
function radius(n: number) {
  let r = dotSize(n)
  if (interactive) r *= Math.min(2, 2 ** ((map.getZoom() - baseZoom) * 0.4))
  return Math.max(0.55, Math.min(24, r))
}
function circle(x: number, y: number, r: number) {
  ctx.beginPath()
  ctx.arc(x, y, r, 0, 2 * Math.PI)
}
function paint() {
  const project = projection()
  ctx.clearRect(0, 0, innerWidth, innerHeight)
  ctx.fillStyle = `rgba(57,255,20,${mix(0.62, 0.29, density)})`
  if (mode === 'jan') ctx.fillStyle = 'rgba(57,255,20,.85)'
  for (let i = 1; i < counts.length; i++) {
    if (!counts[i]) continue
    const [x, y] = project(points[i])
    if (x < -25 || x > innerWidth + 25 || y < -25 || y > innerHeight + 25) continue
    circle(x, y, radius(counts[i]))
    ctx.fill()
  }
  if (selected && counts[selected]) {
    const [x, y] = project(points[selected])
    const r = Math.max(6, radius(counts[selected]))
    circle(x, y, r + 5)
    ctx.strokeStyle = '#ededed'
    ctx.lineWidth = 1.6
    ctx.stroke()
    circle(x, y, r)
    ctx.fillStyle = '#39ff14'
    ctx.fill()
  }
}
function resize() {
  const scale = devicePixelRatio
  ctx.canvas.width = innerWidth * scale
  ctx.canvas.height = innerHeight * scale
  ctx.scale(scale, scale)
  paint()
}
resize()
window.addEventListener('resize', resize)
const labels = [...document.querySelectorAll<HTMLElement>('[data-coords]')]
function positionLabels() {
  for (const label of labels) {
    const [lon, lat] = label.dataset.coords!.split(',').map(Number)
    const { x, y } = map.project([lon, lat])
    label.style.left = x / 2 + 'px'
    label.style.top = y / 2 + 'px'
  }
}
positionLabels()
map.on('move', () => {
  positionLabels()
  if (interactive) paint()
})

export function onPick(callback: (id: number) => void) {
  map.on('click', (event) => {
    const project = projection()
    let best = Infinity,
      id = 0
    for (let i = 1; i < counts.length; i++) {
      if (!counts[i]) continue
      const [x, y] = project(points[i])
      const distance = Math.hypot(x - event.point.x / 2, y - event.point.y / 2)
      if (distance < best && distance < Math.max(radius(counts[i]), 7)) {
        best = distance
        id = i
      }
    }
    callback(id)
  })
}
