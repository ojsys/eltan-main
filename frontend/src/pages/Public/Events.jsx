import { useState } from 'react'
import { Head, router } from '@inertiajs/react'
import { CalendarDays, History, LayoutGrid, SlidersHorizontal, X } from 'lucide-react'
import { Button, Container, EmptyState, PageHero, SectionHeader, Select, cx } from '../../components/ui'
import { categoryIcon, categoryStyle } from '../../lib/categories'
import { ConferenceFeature, EventCard, PastConferenceCard } from '../../components/Cards'

/* Categories first: the clearest way to tell the events apart. */
function Categories({ filters, onChoose }) {
  const chosen = filters.types.find((t) => t.slug === filters.type)
  const pill = 'inline-flex shrink-0 items-center gap-2 rounded-full px-4 py-2 text-sm font-semibold ring-1 ring-inset transition focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand-600'
  const idle = 'bg-white text-stone-700 ring-stone-300 hover:ring-stone-500'
  return (
    <div>
      <div role="group" aria-label="Event category" className="flex flex-wrap gap-2">
        <button type="button" aria-pressed={!filters.type} onClick={() => onChoose('')} className={cx(pill, filters.type ? idle : 'bg-ink text-white ring-ink')}>
          <LayoutGrid className="size-4" aria-hidden />All events
        </button>
        {filters.types.map((t) => {
          const Icon = categoryIcon(t.icon)
          const style = categoryStyle(t.colour)
          const active = t.slug === filters.type
          return (
            <button key={t.slug} type="button" aria-pressed={active} onClick={() => onChoose(t.slug)} className={cx(pill, active ? style.solid : idle)}>
              <Icon className={cx('size-4', !active && style.text)} aria-hidden />{t.name}
            </button>
          )
        })}
      </div>
      {chosen?.description && <p className="mt-3 text-stone-600">{chosen.description}</p>}
    </div>
  )
}

function Filters({ filters }) {
  const [busy, setBusy] = useState(false)
  const apply = (change) => {
    const next = { type: filters.type, mode: filters.mode, month: filters.month, ...change }
    const query = Object.fromEntries(Object.entries(next).filter(([, value]) => value))
    router.get('/events/', query, {
      preserveScroll: true,
      preserveState: true,
      replace: true,
      onStart: () => setBusy(true),
      onFinish: () => setBusy(false),
    })
  }
  return (
    <div className="space-y-5">
    <Categories filters={filters} onChoose={(type) => apply({ type })} />
    <div className={cx('flex flex-col gap-3 rounded-[var(--radius-card)] bg-white p-4 shadow-[var(--shadow-card)] transition sm:flex-row sm:items-end', busy && 'opacity-70')}>
      <div className="hidden items-center gap-2 self-center pr-2 text-sm font-semibold text-stone-500 lg:flex">
        <SlidersHorizontal className="size-4" aria-hidden /> Filter
      </div>
      <Select label="Format" className="flex-1" value={filters.mode} placeholder="Online or in person"
        options={[{ value: 'online', label: 'Online' }, { value: 'in_person', label: 'In person' }]}
        onChange={(e) => apply({ mode: e.target.value })} />
      <div className="flex-1">
        <label htmlFor="event-month" className="mb-1.5 block text-sm font-semibold text-stone-800">Month</label>
        <input id="event-month" type="month" value={filters.month} onChange={(e) => apply({ month: e.target.value })}
          className="block w-full rounded-xl border-0 bg-white px-3.5 py-2.5 text-[0.95rem] ring-1 ring-stone-300 ring-inset focus:ring-2 focus:ring-brand-500 focus:outline-none" />
      </div>
      {filters.active && (
        <Button variant="ghost" onClick={() => apply({ type: '', mode: '', month: '' })} className="h-[2.85rem]">
          <X className="size-4" aria-hidden /> Clear
        </Button>
      )}
    </div>
    </div>
  )
}

export default function Events({ conferences, pastConferences, upcoming, past, filters }) {
  return (
    <>
      <Head title="Events and conferences" />
      <PageHero
        eyebrow="Events"
        title="Learn, meet and grow with ELTAN"
        intro="Webinars, workshops, conferences and special programmes for English language teachers. Many count towards your CPD and come with a certificate."
      />

      {conferences.length > 0 && (
        <section className="pt-14 sm:pt-20">
          <Container className="space-y-6">
            {conferences.map((conference) => <ConferenceFeature key={conference.id} conference={conference} dark />)}
          </Container>
        </section>
      )}

      <section id="upcoming" className="py-14 sm:py-20">
        <Container>
          <div className="mb-8"><Filters filters={filters} /></div>
          <SectionHeader align="left" title="Upcoming" className="!mb-6" />
          {upcoming.length ? (
            <div className="grid gap-6 sm:grid-cols-2 lg:grid-cols-3">
              {upcoming.map((event) => <EventCard key={event.id} event={event} />)}
            </div>
          ) : (
            <EmptyState icon={CalendarDays} title={filters.active ? 'No upcoming events match these filters' : 'Nothing scheduled yet'}>
              {filters.active ? 'Try another category, format or month.' : 'New events are announced here first. Check back soon.'}
            </EmptyState>
          )}

          <SectionHeader align="left" title="Past events" className="!mt-20 !mb-6" />
          {past.length ? (
            <div className="grid gap-6 sm:grid-cols-2 lg:grid-cols-3">
              {past.map((event) => <EventCard key={event.id} event={event} />)}
            </div>
          ) : (
            <EmptyState icon={History} title={filters.active ? 'No past events match these filters' : 'No past events yet'} />
          )}
        </Container>
      </section>

      {pastConferences.length > 0 && (
        <section className="border-t border-line bg-white py-14 sm:py-20">
          <Container>
            <SectionHeader align="left" eyebrow="Archive" title="Past conferences" className="!mb-8" />
            <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-4">
              {pastConferences.map((conference) => <PastConferenceCard key={conference.id} conference={conference} />)}
            </div>
          </Container>
        </section>
      )}
    </>
  )
}
