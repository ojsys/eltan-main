import { useState } from 'react'
import { Head, router, usePage } from '@inertiajs/react'
import { CalendarDays, Search } from 'lucide-react'
import { ButtonLink, Card, EmptyState, Input, cx } from '../../components/ui'
import { DeskTitle, Pager, staffLayout } from '../../layouts/StaffLayout'
import { AppLink } from '../../lib/links'
import { EventRows } from './shared'

const LABELS = { upcoming: 'Upcoming', drafts: 'Drafts', past: 'Past' }

export default function Events({ rows, tabs, tab, query, page, pages }) {
  const { desk } = usePage().props
  const [q, setQ] = useState(query)
  const search = (e) => { e.preventDefault(); router.get('/staff/events/', q.trim() ? { q: q.trim() } : {}) }
  return (
    <>
      <Head title="Events" />
      <DeskTitle title="Events" />
      <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
        <div className="flex gap-1 rounded-full bg-stone-100 p-1">
          {tabs.map((t) => (
            <AppLink key={t.key} href={`/staff/events/?tab=${t.key}`} aria-current={t.key === tab ? 'page' : undefined}
              className={cx('rounded-full px-4 py-1.5 text-sm font-semibold', t.key === tab ? 'bg-white shadow-sm' : 'text-stone-600 hover:text-ink')}>{LABELS[t.key]} <span className="font-normal text-stone-500">{t.count}</span></AppLink>
          ))}
        </div>
        <form onSubmit={search} role="search" className="w-full sm:w-72"><Input icon={Search} type="search" aria-label="Search events" placeholder="Search all events" value={q} onChange={(e) => setQ(e.target.value)} /></form>
      </div>
      {rows.length ? <Card className="overflow-hidden"><EventRows events={rows} /></Card> : (
        <EmptyState icon={CalendarDays} title={query ? `No event matches “${query}”` : tab === 'drafts' ? 'No drafts' : tab === 'past' ? 'No past events' : 'Nothing is scheduled'}
          action={desk.canCreateEvent && !query && <ButtonLink href={desk.newEventUrl}>Create an event</ButtonLink>} />
      )}
      <Pager page={page} pages={pages} href={(n) => `/staff/events/?${new URLSearchParams(query ? { q: query, page: n } : { tab, page: n })}`} />
    </>
  )
}
Events.layout = staffLayout
