import { MercatorCoordinate } from 'maplibre-gl'
import { dropStretch, home, interactive, map, reduced } from './map'
import { cancelPull, justLeft, letGo, pullBack, pulling } from './pull'

const perPixel = 1 / 450
let owner = 'page'
let lastTime = 0
let lastDelta = 0
let coasting = false
let fading = 0
let reportsMomentum = false
let target = 0
let pointer: [number, number] = [0, 0]
let homeward = false
let frame = 0

const mercator = MercatorCoordinate.fromLngLat

function pixels(event: WheelEvent) {
  if (event.deltaMode === WheelEvent.DOM_DELTA_LINE) return event.deltaY * 40
  if (event.deltaMode === WheelEvent.DOM_DELTA_PAGE) return event.deltaY * innerHeight
  return event.deltaY
}

function atHome() {
  const { center, zoom } = home()
  const a = mercator(map.getCenter())
  const b = mercator(center)
  const distance = Math.hypot(a.x - b.x, a.y - b.y) * 256 * 2 ** zoom
  return !frame && Math.abs(map.getZoom() - zoom) < 0.02 && distance < 2
}

function rises(delta: number) {
  return Math.abs(delta) > Math.abs(lastDelta) * 1.5 + 8
}

// tells whether the fingers have left the trackpad and only momentum is scrolling
function coasts(event: WheelEvent, delta: number, paused: boolean) {
  const flag = (event as WheelEvent & { momentum?: boolean }).momentum
  if (flag) reportsMomentum = true
  if (reportsMomentum) return Boolean(flag)
  // other browsers do not say, so look for a few steadily shrinking events
  const ratio = delta / lastDelta
  if (paused || ratio < 0 || rises(delta)) {
    fading = 0
    return false
  }
  if (coasting) return true
  if (ratio > 0.6 && ratio < 0.98) fading++
  else fading = 0
  return fading >= 4
}

function scrollsPanel(event: WheelEvent) {
  const panel = (event.target as Element).closest('#fields, #earlier')
  return panel !== null && panel.scrollHeight > panel.clientHeight
}

function zoomAtPointer(zoom: number) {
  map.zoomTo(zoom, { around: map.unproject(pointer), duration: 0 })
}

// picks the one straight zoom out that ends exactly on the city view
function zoomHome(zoom: number) {
  const end = home()
  const width = (z: number) => 2 ** -z
  const now = width(end.zoom) - width(map.getZoom())
  const ratio = (width(end.zoom) - width(zoom)) / now
  const center = mercator(map.getCenter())
  const city = mercator(end.center)
  center.x = city.x + (center.x - city.x) * ratio
  center.y = city.y + (center.y - city.y) * ratio
  map.jumpTo({ center: center.toLngLat(), zoom })
}

function moveTo(zoom: number) {
  if (homeward) zoomHome(zoom)
  else zoomAtPointer(zoom)
}

function glide() {
  frame = 0
  if (!interactive) return
  const left = target - map.getZoom()
  if (Math.abs(left) < 0.004 || reduced.matches) {
    moveTo(target)
    return
  }
  moveTo(map.getZoom() + left * 0.3)
  frame = requestAnimationFrame(glide)
}

function takeOver() {
  if (!pulling()) return
  cancelPull()
  dropStretch()
}

function stop() {
  cancelAnimationFrame(frame)
  frame = 0
}

function zoomBy(change: number) {
  let from = map.getZoom()
  if (frame) from = target
  target = Math.min(map.getMaxZoom(), from + change)
  if (!frame) frame = requestAnimationFrame(glide)
}

function returnHome() {
  const end = home()
  if (map.getZoom() - end.zoom > 0.02) return false
  stop()
  // the next scroll up pulls toward the story, so line the map up with it first
  if (!atHome() && !map.isMoving())
    map.easeTo({ ...end, duration: 250, animate: !reduced.matches })
  return true
}

function scroll(delta: number) {
  homeward = delta < 0
  if (homeward && returnHome()) return
  zoomBy(delta * perPixel)
  if (homeward) target = Math.max(home().zoom, target)
}

function pinch(delta: number) {
  homeward = false
  zoomBy(-Math.max(-1, Math.min(1, delta * 0.01)))
}

function onWheel(event: WheelEvent) {
  const delta = pixels(event)
  if (!delta) return
  const gap = event.timeStamp - lastTime
  const wasCoasting = coasting
  const turned = delta * lastDelta < 0
  const risen = rises(delta)
  coasting = coasts(event, delta, gap > 150)
  const fresh = !coasting && (wasCoasting || turned || gap > 150)
  lastTime = event.timeStamp
  lastDelta = delta
  // the pull that broke free should not carry on through the whole story
  if (owner === 'pull' && justLeft(coasting, fresh)) {
    event.preventDefault()
    return
  }
  if (!interactive) {
    owner = 'page'
    return
  }
  pointer = [event.clientX * 2, event.clientY * 2]
  if (event.ctrlKey || event.metaKey) {
    event.preventDefault()
    takeOver()
    pinch(delta)
    return
  }
  if (scrollsPanel(event)) return
  if (fresh || (owner === 'page' && !coasting && risen)) {
    owner = 'map'
    if (delta < 0 && (pulling() || atHome())) owner = 'pull'
  }
  // leftover momentum from the story should not throw the map forward
  if (owner === 'page') return
  // browsers will not let us stop a scroll that already started
  if (!event.cancelable && delta < 0) return
  event.preventDefault()
  if (owner === 'pull') {
    if (coasting) letGo()
    else pullBack(-delta, event.timeStamp, gap)
    return
  }
  takeOver()
  scroll(delta)
}

window.addEventListener('wheel', onWheel, { passive: false })
window.addEventListener('pointerdown', stop)
