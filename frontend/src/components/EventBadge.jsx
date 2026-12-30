import { BadgeCheck, Trophy } from 'lucide-react'
import { categoryIcon } from '../lib/categories'
import { AppLink } from '../lib/links'
import { cx } from './ui'

/* Badges for ELTAN events (props from events/badges.py).

   A badge with uploaded artwork shows the artwork. Otherwise it is drawn: a
   seal in the event type's colour carrying the type, a short name and the
   month it was held. Text is sized in container units so one drawing works
   from a 48px chip to a 320px showcase. */

const PALETTES = {
  orange: ['#fbbf77', '#e67918', '#9a4a07'],
  teal: ['#7ee0d2', '#0d9488', '#0b4f4a'],
  indigo: ['#b4bcfd', '#4f46e5', '#2b2775'],
  rose: ['#fdb0ba', '#e11d48', '#7c1230'],
  emerald: ['#86e9c1', '#059669', '#064e3b'],
  plum: ['#f0abfc', '#a21caf', '#5b0f63'],
  slate: ['#d5dde8', '#475569', '#1e293b'],
  gold: ['#fde68a', '#c9971c', '#7a5208'],
}

// Awards have their own icons; event badges take their category's.
const AWARD_ICONS = { professional: BadgeCheck, award: Trophy }

const MONTHS = ['JAN', 'FEB', 'MAR', 'APR', 'MAY', 'JUN', 'JUL', 'AUG', 'SEP', 'OCT', 'NOV', 'DEC']

export function heldParts(held) {
  const [year, month] = String(held || '').split('-').map(Number)
  return { year, month }
}

/* A twelve-point rosette, the classic award seal. */
function sealPath(points = 12, outer = 50, inner = 45.5, cx0 = 50, cy0 = 50) {
  const step = Math.PI / points
  let d = ''
  for (let i = 0; i < points * 2; i += 1) {
    const r = i % 2 === 0 ? outer : inner
    const a = i * step - Math.PI / 2
    d += `${i ? 'L' : 'M'}${(cx0 + r * Math.cos(a)).toFixed(2)},${(cy0 + r * Math.sin(a)).toFixed(2)}`
  }
  return `${d}Z`
}
const SEAL = sealPath()

export function EventBadge({ badge, className, title }) {
  const label = title ?? `${badge.label} badge: ${badge.title}`
  const a11y = label ? { role: 'img', 'aria-label': label } : { 'aria-hidden': true }
  if (badge.image) {
    return <img src={badge.image} alt={label} className={cx('aspect-square object-contain drop-shadow-sm', className)} loading="lazy" />
  }
  const [light, mid, dark] = PALETTES[badge.colour] || PALETTES.orange
  const Icon = AWARD_ICONS[badge.kindSlug] || categoryIcon(badge.icon)
  const { year, month } = heldParts(badge.held)
  const gid = `eb-${badge.id}`
  return (
    <span {...a11y} className={cx('relative inline-block aspect-square shrink-0 [container-type:inline-size]', className)}>
      <svg viewBox="0 0 100 100" className="absolute inset-0 size-full drop-shadow-[0_2px_4px_rgba(0,0,0,0.18)]" aria-hidden>
        <defs>
          <radialGradient id={`${gid}-g`} cx="32%" cy="26%" r="80%">
            <stop offset="0" stopColor={light} /><stop offset="0.5" stopColor={mid} /><stop offset="1" stopColor={dark} />
          </radialGradient>
          <linearGradient id={`${gid}-r`} x1="0" x2="0" y1="0" y2="1">
            <stop offset="0" stopColor="#fff" /><stop offset="1" stopColor="#f1ede8" />
          </linearGradient>
        </defs>
        <path d={SEAL} fill={`url(#${gid}-g)`} />
        {badge.colour === 'gold' && <circle cx="50" cy="50" r="42" fill="none" stroke="#fff7d6" strokeOpacity="0.8" strokeWidth="1.4" />}
        <circle cx="50" cy="50" r="38.5" fill="none" stroke="#fff" strokeOpacity="0.55" strokeWidth="1" />
        <circle cx="50" cy="50" r="35" fill="none" stroke="#fff" strokeOpacity="0.25" strokeWidth="0.6" strokeDasharray="1.2 1.6" />
        {/* the ribbon across the foot, carrying the month */}
        <path d="M14,66 h72 l-4,6 4,6 h-72 l4,-6z" fill={`url(#${gid}-r)`} />
      </svg>
      <span className="absolute inset-x-0 top-[17%] flex flex-col items-center text-white">
        <span className="text-[6.5cqw] font-bold tracking-[0.25em] opacity-90">ELTAN</span>
        <Icon className="mt-[2cqw] size-[19cqw]" strokeWidth={1.75} aria-hidden />
        <span className="mt-[1.5cqw] line-clamp-1 max-w-[62%] text-center text-[7.5cqw] leading-tight font-extrabold tracking-wide uppercase">{badge.label}</span>
      </span>
      <span className="absolute inset-x-0 top-[66%] flex h-[12%] items-center justify-center text-[7cqw] font-extrabold tracking-[0.14em]" style={{ color: dark }}>
        {badge.ribbon || (month ? `${MONTHS[month - 1]} ${year}` : year)}
      </span>
    </span>
  )
}

/* A wall of badges, each opening its own page. */
export function BadgeShelf({ badges, className, size = 'size-24' }) {
  return (
    <ul className={cx('grid grid-cols-[repeat(auto-fill,minmax(7.5rem,1fr))] gap-x-3 gap-y-5', className)}>
      {badges.map((b) => (
        <li key={b.id}>
          <AppLink href={b.url} className="group flex flex-col items-center text-center">
            <EventBadge badge={b} className={cx(size, 'transition duration-200 group-hover:-translate-y-0.5 group-hover:scale-105')} />
            <span className="mt-2 line-clamp-2 text-sm leading-snug font-semibold group-hover:text-brand-700">{b.title}</span>
            <span className="text-xs text-stone-500">{b.kind}{b.cpdHours ? ` · ${b.cpdHours} CPD h` : ''}</span>
          </AppLink>
        </li>
      ))}
    </ul>
  )
}

/* The year's monthly webinars, one dot a month. */
export function WebinarYear({ progress, className }) {
  const STATE = {
    earned: 'bg-brand-500 text-white',
    missed: 'bg-stone-200 text-stone-500',
    upcoming: 'bg-white text-brand-700 border border-dashed border-brand-400',
    none: 'text-stone-300',
  }
  const DESCRIBE = { earned: 'badge earned', missed: 'webinar missed', upcoming: 'webinar coming up', none: 'no webinar' }
  return (
    <div className={className}>
      <div className="flex items-baseline justify-between gap-2">
        <p className="text-sm font-bold">{progress.year} monthly webinars</p>
        <p className="text-sm text-stone-500"><strong className="text-ink">{progress.earned}</strong> of {progress.held} attended</p>
      </div>
      <ol className="mt-3 flex justify-between gap-1">
        {progress.months.map((m) => (
          <li key={m.month} title={`${MONTHS[m.month - 1]}: ${DESCRIBE[m.state]}`}
            className={cx('grid size-6 place-items-center rounded-full text-[0.6rem] font-bold sm:size-7', STATE[m.state])}>
            <span className="sr-only">{MONTHS[m.month - 1]}: {DESCRIBE[m.state]}</span>
            <span aria-hidden>{MONTHS[m.month - 1][0]}</span>
          </li>
        ))}
      </ol>
      <p className="mt-3 flex flex-wrap gap-x-4 gap-y-1 text-xs text-stone-500">
        <span className="flex items-center gap-1.5"><span className="size-2.5 rounded-full bg-brand-500" />Badge earned</span>
        <span className="flex items-center gap-1.5"><span className="size-2.5 rounded-full bg-stone-200" />Missed</span>
        <span className="flex items-center gap-1.5"><span className="size-2.5 rounded-full border border-dashed border-brand-400" />Coming up</span>
      </p>
    </div>
  )
}
