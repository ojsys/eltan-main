import { Copy, Users } from 'lucide-react'
import { CategoryChip } from '../../components/CategoryChip'
import { Badge } from '../../components/ui'
import { AppLink } from '../../lib/links'

const TONE = { draft: 'neutral', published: 'brand', ongoing: 'live', completed: 'neutral', cancelled: 'danger' }

export function StatusBadge({ event }) {
  return <Badge tone={TONE[event.status]}>{event.statusLabel}</Badge>
}

const day = (value, options) => new Date(`${value}T12:00:00`).toLocaleDateString('en-GB', options)

export function EventRow({ event }) {
  return (
    <li className="relative flex items-center gap-4 px-4 py-3.5 transition hover:bg-stone-50 sm:px-5">
      <span className="grid w-12 shrink-0 place-items-center rounded-xl bg-stone-100 py-1.5 text-center">
        <span className="text-xs font-semibold text-stone-500">{day(event.start, { month: 'short' })}</span>
        <span className="text-lg leading-none font-extrabold">{day(event.start, { day: 'numeric' })}</span>
      </span>
      <div className="min-w-0 flex-1">
        <AppLink href={event.url} className="block truncate font-bold after:absolute after:inset-0">{event.title}</AppLink>
        <div className="mt-1 flex flex-wrap items-center gap-x-3 gap-y-1 text-sm text-stone-600">
          {event.category && <CategoryChip category={event.category} />}
          <StatusBadge event={event} />
          <span>{day(event.start, { year: 'numeric', month: 'short', day: 'numeric' })}{event.time && `, ${event.time}`}</span>
        </div>
      </div>
      {event.registeredHere && (
        <span className="hidden shrink-0 items-center gap-1.5 text-sm font-semibold text-stone-700 sm:inline-flex" title="Confirmed registrations">
          <Users className="size-4 text-stone-400" aria-hidden />{event.registered}{event.capacity ? ` of ${event.capacity}` : ''}<span className="sr-only"> registered</span>
        </span>
      )}
      {event.copyUrl && (
        <AppLink href={event.copyUrl} aria-label={`Duplicate ${event.title}`} title="Duplicate" className="relative z-10 grid size-9 shrink-0 place-items-center rounded-full text-stone-500 hover:bg-stone-200 hover:text-ink"><Copy className="size-4" /></AppLink>
      )}
    </li>
  )
}

export function EventRows({ events }) {
  return <ul className="divide-y divide-line">{events.map((event) => <EventRow key={event.id} event={event} />)}</ul>
}
