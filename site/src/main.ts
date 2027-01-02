import { defaults, filter, format, load, reports, stages, type Data } from './data'
import { chart, note, setup, update } from './explore'
import { draw, reduced, setCamera, setPlaces, setStretch, stretch } from './map'
import { $, dismiss } from './overlays'
import './zoom'

const intro = $('#intro')
const scene = $('#scene')
const history = $('#history')
const explore = $('#explore')
const dots = $('#dots')
const clamp = (n: number) => Math.max(0, Math.min(n, 1))
let ready = false,
  active = false
let d: Data
let frames: ReturnType<typeof stages>
let years: Uint32Array
let recent: Uint32Array
let caption = ''
let previous = -1
let pending = false
let city = false

function story(p: number) {
  const still = reduced.matches
  const last = frames.length - 1
  let step = Math.min(last, Math.floor((Math.max(0, p - 0.51) / 0.23) * last))
  if (still) {
    step = 0
    if (p >= 0.7) step = last
  }
  let collapse = clamp((p - 0.9) * 10)
  if (still) collapse = 0
  const frame = frames[step]
  if (step !== previous) {
    previous = step
    let mode = 'history'
    if (!step) mode = 'jan'
    draw(frame.counts, mode)
    $('strong').textContent = String(d.first + Math.max(0, step - 1))
    let text = reports(frame.total) + ' in January'
    if (step) text = reports(frame.total) + ' since ' + d.first
    if (step === last) text = caption
    scene.classList.toggle('first', !step)
    $('#scene p').textContent = text
    chart(years, step)
    note(
      format(frame.total - frame.counts[0]) +
        ' of ' +
        reports(frame.total) +
        ' are on the map.',
      ' The rest have no usable location.',
    )
  }
  history.hidden = !step
  history.style.setProperty('--fold', String(collapse))
  scene.style.opacity = String(1 - collapse)
  $('#note').style.opacity = String(Number(step > 0) * (1 - collapse))
  dots.style.opacity = String(1 - collapse)
  $('#thin').style.opacity = String(collapse)
}

function render(force = false) {
  pending = false
  const length = document.documentElement.scrollHeight - innerHeight
  const p = clamp(scrollY / length)
  const end = ready && scrollY >= length - 1
  let camera = p
  if (reduced.matches) {
    if (city !== p >= 0.3) {
      city = p >= 0.3
      $('#map').animate([{ opacity: 0 }, { opacity: 1 }], 120)
    }
    camera = 0
    if (city) camera = 0.5
  }
  setCamera(camera, end, force)
  intro.hidden = p >= 0.35
  intro.style.opacity = String(clamp(1 - p / 0.35))
  if (!reduced.matches) intro.style.transform = 'translateY(' + -p * 1320 + 'px)'
  else intro.style.transform = ''
  $('#skip').style.opacity = String(clamp(1 - p * 9))
  $('#cities').style.opacity = String(clamp((0.48 - p) * 6))
  if (!ready) return
  const visible = p >= 0.5 - 1 / length && !end
  scene.hidden = !visible
  dots.hidden = !visible && !end
  $('#thin').hidden = !visible
  explore.hidden = !end
  history.inert = !end
  document.body.classList.toggle('active', end)
  if (end) {
    if (!active || force) {
      history.hidden = false
      history.style.removeProperty('--fold')
      $('#note').style.opacity = '1'
      dots.style.opacity = '1'
      update()
    }
    previous = -1
  } else {
    if (active) dismiss()
    if (visible) {
      if (previous < 0) cacheRecent()
      story(p)
    } else {
      previous = -1
      history.hidden = true
      $('#note').style.opacity = '0'
    }
  }
  active = end
}

function cacheRecent() {
  if (ready) {
    const target = $<HTMLCanvasElement>('#thin')
    const source = $<HTMLCanvasElement>('#dots')
    const held = stretch
    setStretch(0)
    setCamera(0.5, false, true)
    draw(recent, 'recent')
    target.width = source.width
    target.height = source.height
    target.getContext('2d')!.drawImage(source, 0, 0)
    setStretch(held)
    previous = -1
  }
}
function resize() {
  previous = -1
  render(true)
}
window.addEventListener('scroll', () => {
  if (!pending) requestAnimationFrame(() => render())
  pending = true
})
window.addEventListener('resize', resize)
reduced.addEventListener('change', resize)
$('#skip').onclick = () => {
  window.scrollTo(0, document.documentElement.scrollHeight)
  render()
  $('#filters .toggle').focus({ preventScroll: true })
}
render()
load()
  .then((data) => {
    d = data
    setPlaces(d.places)
    setup(d)
    frames = stages(d)
    const result = filter(d, defaults)
    years = result.years
    recent = result.counts
    const peak = Math.max(...years)
    const y = d.first + years.indexOf(peak)
    const total = format(years.at(-1)!)
    caption = `Reports climbed to ${format(peak)} in ${y}, then fell to ${total} in ${d.last}.`
    if (d.partial) {
      caption = `Reports peaked at ${format(peak)} in ${y}. There are ${total} so far in ${d.last}.`
    }
    if (y === d.last) caption = `Reports reached a peak of ${format(peak)} in ${y}.`
    $('#since').textContent = 'since ' + d.first + ', '
    $('#summary').textContent = reports(frames[0].total) + ' in January ' + d.first + '. ' + caption
    ready = true
    resize()
  })
  .catch((error) => {
    $('#summary').className = 'error'
    $('#summary').textContent = 'Could not load reports. Refresh to try again.'
    console.error(error)
  })
