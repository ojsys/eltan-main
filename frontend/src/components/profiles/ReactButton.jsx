import { useEffect, useRef, useState } from 'react'
import { cx } from '../ui'
import { REACTION_STYLE } from './reactionStyle'

/*
 * Like, or another reaction: hover, or press and hold on a touch screen, to
 * choose. Pressing again takes it back. `small` is the text button under a comment.
 */
export default function ReactButton({ reactions, reactionKinds, onReact, small = false }) {
  const [picker, setPicker] = useState(false)
  const holder = useRef(null)
  const timer = useRef(null)
  const held = useRef(false)
  const mine = reactions.mine
  const style = REACTION_STYLE[mine] || REACTION_STYLE.like
  const label = reactionKinds.find((r) => r.kind === mine)?.label || 'Like'

  const stopTimer = () => { clearTimeout(timer.current); timer.current = null }
  useEffect(() => stopTimer, [])
  useEffect(() => {
    if (!picker) return undefined
    const away = (e) => { if (!holder.current?.contains(e.target)) setPicker(false) }
    document.addEventListener('pointerdown', away)
    return () => document.removeEventListener('pointerdown', away)
  }, [picker])

  // On a comment the choices wait a moment, so passing over a thread does not set them all off.
  const enter = (e) => {
    if (e.pointerType !== 'mouse') return
    if (small) timer.current = setTimeout(() => setPicker(true), 300)
    else setPicker(true)
  }
  const choose = (kind) => { stopTimer(); setPicker(false); onReact(kind) }

  return (
    <div className="relative" ref={holder} onPointerEnter={enter} onPointerLeave={(e) => { if (e.pointerType === 'mouse') { stopTimer(); setPicker(false) } }}>
      {picker && (
        <div role="group" aria-label="Choose a reaction" className={cx('absolute bottom-full z-10 flex animate-toast gap-1 rounded-full bg-white p-1.5 shadow-[var(--shadow-lift)]', small ? '-left-8' : 'left-0 mb-1')}>
          {reactionKinds.map(({ kind, label: name }) => {
            const { Icon, bg } = REACTION_STYLE[kind]
            return (
              <button key={kind} type="button" title={name} aria-label={name} onClick={() => choose(kind)}
                className={cx('grid place-items-center rounded-full text-white transition hover:-translate-y-1 hover:scale-110', small ? 'size-9' : 'size-10', bg)}>
                <Icon className={small ? 'size-4.5' : 'size-5'} />
              </button>
            )
          })}
        </div>
      )}
      <button type="button" aria-pressed={!!mine}
        onFocus={(e) => { if (e.target.matches(':focus-visible')) setPicker(true) }}
        onPointerDown={(e) => { held.current = false; if (e.pointerType !== 'mouse') timer.current = setTimeout(() => { held.current = true; setPicker(true) }, 350) }}
        onPointerUp={stopTimer} onPointerCancel={stopTimer} onContextMenu={(e) => { if (held.current || timer.current) e.preventDefault() }}
        onClick={() => { if (held.current) held.current = false; else choose(mine || 'like') }}
        className={cx('touch-manipulation font-semibold select-none [-webkit-touch-callout:none]', mine ? style.color : small ? 'hover:text-ink' : 'text-stone-600',
          small ? 'py-1' : 'flex w-full items-center justify-center gap-2 rounded-xl py-2.5 text-sm transition hover:bg-stone-50')}>
        {!small && <style.Icon className="size-4.5" fill={mine ? 'currentColor' : 'none'} fillOpacity={0.15} />}{label}
      </button>
    </div>
  )
}
