import { reduced, setStretch, stretch } from './map'
import { $ } from './overlays'

// distances are wheel pixels, speeds are pixels per millisecond
const fullPull = 1600
const flick = 2400
const glide = 200
// UIScrollView's rubber band: offset = (1 - 1 / (x * 0.55 / size + 1)) * size
const reach = 2
const give = 0.55 / (450 * reach)
// the macOS return rate per second: fastest the moment the fingers lift
const spring = 12.5
let distance = 0
let held = false
let hold = 70
let lastPull = 0
let samples: [number, number][] = []
let from = 0
let releasedAt = 0
let frame = 0
let leftAt = -Infinity

const band = (x: number) => reach * (1 - 1 / (x * give + 1))
const unband = (zoom: number) => (1 / (1 - zoom / reach) - 1) / give

export const pulling = () => held || stretch > 0

export function justLeft(coasting: boolean, fresh: boolean) {
  const time = performance.now() - leftAt
  if (fresh) return time < 500
  return coasting || time < 2000
}

function leave() {
  const length = document.documentElement.scrollHeight - innerHeight
  let behavior: ScrollBehavior = 'smooth'
  if (reduced.matches) behavior = 'instant'
  leftAt = performance.now()
  // the timeline is fully visible at this point of the story
  window.scrollTo({ top: length * 0.9, behavior })
}

function speed() {
  const end = samples.at(-1)![0]
  const last = samples.filter(([time]) => end - time < 80)
  const time = end - last[0][0]
  // one lone event says nothing about speed
  if (time < 5) return 0
  return last.slice(1).reduce((sum, [, size]) => sum + size, 0) / time
}

function release() {
  held = false
  from = stretch
  releasedAt = performance.now()
}

export function letGo() {
  if (!held) return
  if (distance + speed() * glide >= flick) leave()
  release()
}

function step(now: number) {
  frame = 0
  if (held && now - lastPull > hold) letGo()
  if (held) {
    const goal = band(distance)
    setStretch(stretch + (goal - stretch) * 0.6)
  } else {
    const time = (Math.max(0, now - releasedAt) / 1000) * spring
    let next = from * Math.exp(-time)
    if (next < 0.002) next = 0
    setStretch(next)
  }
  if (pulling()) frame = requestAnimationFrame(step)
}

export function cancelPull() {
  cancelAnimationFrame(frame)
  frame = 0
  held = false
}

export function pullBack(size: number, time: number, gap: number) {
  if (!held) {
    held = true
    distance = unband(stretch)
    samples = []
    hold = 70
  }
  // notches on a mouse wheel arrive further apart than trackpad events
  if (gap > 40 && gap < 200) {
    hold = 200
    if (size >= 100) size *= 2
  }
  distance += size
  samples.push([time, size])
  lastPull = performance.now()
  if (distance >= fullPull) {
    leave()
    release()
  }
  if (!frame) frame = requestAnimationFrame(step)
}

$('#timeline').onclick = leave
