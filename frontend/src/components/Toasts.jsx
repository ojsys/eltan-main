import { useEffect, useState } from 'react'
import { usePage } from '@inertiajs/react'
import { X } from 'lucide-react'
import { alertIcon, cx } from './ui'

const TONES = {
  success: 'text-emerald-600',
  error: 'text-red-600',
  warning: 'text-amber-600',
  info: 'text-sky-600',
}

/* Django's flash messages ("Welcome back", "Payment received") as toasts. */
export default function Toasts() {
  const { flash } = usePage().props
  const [items, setItems] = useState([])

  useEffect(() => {
    if (!flash?.length) return
    const stamp = Date.now()
    setItems((current) => [...current, ...flash.map((item, i) => ({ ...item, id: `${stamp}-${i}` }))])
  }, [flash])

  useEffect(() => {
    if (!items.length) return undefined
    const timer = setTimeout(() => setItems((current) => current.slice(1)), 7000)
    return () => clearTimeout(timer)
  }, [items])

  if (!items.length) return null
  return (
    <div className="pointer-events-none fixed inset-x-0 top-20 z-50 flex flex-col items-center gap-2 px-4 sm:right-6 sm:left-auto sm:items-end">
      {items.map((item) => {
        const Icon = alertIcon(item.level)
        return (
          <div key={item.id} role="status"
            className="pointer-events-auto flex w-full max-w-sm animate-toast items-start gap-3 rounded-2xl bg-white p-4 text-sm shadow-[var(--shadow-lift)]">
            <Icon className={cx('mt-0.5 size-5 shrink-0', TONES[item.level] || TONES.info)} aria-hidden />
            <p className="flex-1 leading-snug text-stone-800">{item.text}</p>
            <button type="button" aria-label="Dismiss" className="-m-1 rounded-full p-1 text-stone-400 hover:bg-stone-100 hover:text-stone-700"
              onClick={() => setItems((current) => current.filter((other) => other.id !== item.id))}>
              <X className="size-4" />
            </button>
          </div>
        )
      })}
    </div>
  )
}
