import { useEffect, useRef } from 'react'

/*
 * What every window that opens over the page needs: Esc and the browser's Back
 * button close it (the top one only, when one opens over another), Tab stays
 * inside, the page behind does not scroll, and focus returns to where it was.
 * `back: false` leaves Back alone, for a window that keeps its own address.
 * Put the returned ref on the dialog's outer element.
 */
const open = []                 // { id, close }, the top one last
let nextId = 1
let ownBacks = 0                // history.back() calls made here, tidying up after a dialog

/* One listener for all of them, ahead of Inertia's, which would redraw the page. */
function onBack(e) {
  if (ownBacks) {
    ownBacks -= 1
    e.stopImmediatePropagation()
  } else if (open[open.length - 1]?.back) {
    e.stopImmediatePropagation()
    open[open.length - 1].close()
  }
}
if (typeof window !== 'undefined') window.addEventListener('popstate', onBack, true)

const FOCUSABLE = 'a[href], button:not([disabled]), textarea, input, select, [tabindex]:not([tabindex="-1"])'

export default function useDialog(onClose, { focus, back = true } = {}) {
  const box = useRef(null)
  const close = useRef(onClose)
  close.current = onClose

  useEffect(() => {
    const id = nextId; nextId += 1
    const before = document.activeElement
    const isTop = () => open[open.length - 1]?.id === id
    const entry = { id, back, close: () => close.current() }
    open.push(entry)
    document.body.style.overflow = 'hidden'
    ;(focus?.current || box.current?.querySelector(FOCUSABLE))?.focus()

    const key = (e) => {
      if (!isTop()) return
      if (e.key === 'Escape') { e.preventDefault(); close.current() }
      if (e.key !== 'Tab' || !box.current) return
      const items = [...box.current.querySelectorAll(FOCUSABLE)].filter((el) => el.offsetParent !== null || el === document.activeElement)
      const [first, last] = [items[0], items[items.length - 1]]
      if (!first) return
      if (!box.current.contains(document.activeElement)) { e.preventDefault(); first.focus() }
      else if (e.shiftKey && document.activeElement === first) { e.preventDefault(); last.focus() }
      else if (!e.shiftKey && document.activeElement === last) { e.preventDefault(); first.focus() }
    }
    document.addEventListener('keydown', key)

    // An extra history entry for Back to use up.
    if (back) window.history.pushState({ ...window.history.state, dialog: id }, '')

    return () => {
      open.splice(open.indexOf(entry), 1)
      document.removeEventListener('keydown', key)
      if (!open.length) document.body.style.overflow = ''
      if (window.history.state?.dialog === id) {
        ownBacks += 1
        window.history.back()
      }
      before?.focus?.({ preventScroll: true })
    }
  }, []) // eslint-disable-line react-hooks/exhaustive-deps

  return box
}
