import { home, interactive, map, reduced } from './map'
import { $ } from './overlays'

const needed = 1300
const stretch = 0.4
const button = $('#timeline')
const label = $('#timeline span')
let pull = 0
let shown = 0
let peak = 0
let lastPull = 0
let lastFrame = 0
let frame = 0
let breaking = false
let leftAt = -Infinity

export const pulling = () => pull > 0 || shown > 0
export function justLeft(fresh: boolean) {
  const time = performance.now() - leftAt
  if (fresh) return breaking || time < 500
  return breaking || time < 2000
}

// gives easily at first, then resists more the further it goes
const resist = (progress: number) => Math.log1p(9 * progress) / Math.log(10)

function leave() {
  const length = document.documentElement.scrollHeight - innerHeight
  let behavior: ScrollBehavior = 'smooth'
  if (reduced.matches) behavior = 'instant'
  leftAt = performance.now()
  // the timeline is fully visible at this point of the story
  window.scrollTo({ top: length * 0.9, behavior })
}

function show() {
  let progress = pull / needed
  if (breaking) progress = 1
  button.style.setProperty('--pull', String(progress))
  button.classList.toggle('pulling', progress > 0.04)
  label.textContent = 'Timeline'
  if (progress > 0.04) label.textContent = 'Keep scrolling for the timeline'
  if (reduced.matches) return
  const { center, zoom } = home()
  map.jumpTo({ center, zoom: zoom - stretch * shown })
}

function settle() {
  shown = 0
  const left = breaking
  show()
  breaking = false
  if (left) leave()
  show()
}

function step(now: number) {
  frame = 0
  if (!interactive) {
    cancelPull()
    return
  }
  const time = Math.min(50, now - lastFrame)
  lastFrame = now
  // a short hold lets two strokes on a small trackpad add up
  if (now - lastPull > 220) pull *= Math.exp(-time / 80)
  if (pull < 2) pull = 0
  const goal = resist(pull / needed)
  shown += (goal - shown) * (1 - Math.exp(-time / 45))
  if (!pull && shown < 0.01) {
    settle()
    return
  }
  show()
  frame = requestAnimationFrame(step)
}

export function cancelPull() {
  cancelAnimationFrame(frame)
  frame = 0
  pull = 0
  shown = 0
  breaking = false
  button.style.setProperty('--pull', '0')
  button.classList.remove('pulling')
  label.textContent = 'Timeline'
}

// trackpad momentum fades, so the further below its peak the less it counts
function force(size: number, gap: number) {
  // a mouse wheel sends a few big, even clicks instead of a stream
  if (size >= 80 && size > peak * 0.9 && gap > 40 && gap < 400) return 260
  return Math.min(60, size * (size / peak) ** 2)
}

export function pullBack(size: number, gap: number, fresh: boolean) {
  if (breaking) return
  if (fresh) peak = 0
  peak = Math.max(peak, size)
  pull += force(size, gap)
  lastPull = performance.now()
  if (pull >= needed) {
    breaking = true
    pull = 0
  }
  if (frame) return
  lastFrame = lastPull
  frame = requestAnimationFrame(step)
}

button.onclick = () => {
  cancelPull()
  leave()
}
