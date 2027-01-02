import { map, phone } from './map'

export const $ = <T extends HTMLElement = HTMLElement>(selector: string) =>
  document.querySelector<T>(selector)!
const panels = [...document.querySelectorAll<HTMLElement>('.overlay')]
const timers = new Map<HTMLElement, number>()
let dragging = false
let restoring = false

function cancel(panel: HTMLElement) {
  clearTimeout(timers.get(panel))
}
export function close(panel: HTMLElement) {
  cancel(panel)
  panel.classList.remove('open', 'pinned')
  panel.querySelector('.toggle')!.setAttribute('aria-expanded', 'false')
}
export function dismiss() {
  panels.forEach(close)
}
export function pin(panel: HTMLElement) {
  open(panel)
  panel.classList.add('pinned')
}
function open(panel: HTMLElement) {
  if (dragging || !document.body.classList.contains('active')) return
  for (const other of panels) {
    if (other !== panel && (phone.matches || !other.classList.contains('pinned'))) close(other)
  }
  cancel(panel)
  panel.classList.add('open')
  panel.querySelector('.toggle')!.setAttribute('aria-expanded', 'true')
}
map.on('dragstart', () => {
  dragging = true
})
map.on('dragend', () => {
  dragging = false
})

for (const panel of panels) {
  const toggle = panel.querySelector<HTMLButtonElement>('.toggle')!
  panel.addEventListener('pointerenter', (event) => {
    if (event.pointerType !== 'mouse' || dragging || phone.matches) return
    cancel(panel)
    timers.set(
      panel,
      window.setTimeout(() => open(panel), 80),
    )
  })
  function leave() {
    cancel(panel)
    timers.set(
      panel,
      window.setTimeout(() => {
        if (!panel.classList.contains('pinned') && !panel.matches(':focus-within')) close(panel)
      }, 150),
    )
  }
  panel.addEventListener('pointerleave', leave)
  panel.addEventListener('focusin', () => {
    if (!restoring) open(panel)
  })
  panel.addEventListener('focusout', () => {
    if (!panel.matches(':hover') || phone.matches) leave()
  })
  panel.addEventListener('click', (event) => {
    const target = event.target as HTMLElement
    if (!panel.contains(target)) return
    if (target.closest('.close')) return close(panel)
    if (target.closest('select,input,label,#suggestions,#earlier,#bars')) return
    if (panel.classList.contains('pinned')) close(panel)
    else {
      pin(panel)
    }
  })
  panel.addEventListener('keydown', (event) => {
    if (event.key !== 'Escape') return
    restoring = true
    toggle.focus({ preventScroll: true })
    restoring = false
    dismiss()
  })
}
window.addEventListener('keydown', (event) => {
  if (event.key === 'Escape') dismiss()
})
