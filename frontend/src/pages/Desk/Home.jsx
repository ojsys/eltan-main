import { Head, usePage } from '@inertiajs/react'
import { ArrowRight, CalendarPlus, CircleAlert, CircleCheck } from 'lucide-react'
import { ButtonLink, Card } from '../../components/ui'
import { DeskTitle, staffLayout } from '../../layouts/StaffLayout'
import { categoryIcon, categoryStyle, timeLeft } from '../../lib/categories'
import { AppLink } from '../../lib/links'
import { staffIcon } from '../../lib/staffIcons'
import { cx } from '../../components/ui'
import { EventRows } from './shared'

function Panel({ title, action, children }) {
  return (
    <Card as="section" className="overflow-hidden">
      <div className="flex items-center justify-between gap-3 px-5 pt-5 pb-3"><h2 className="text-lg font-bold">{title}</h2>{action}</div>
      {children}
    </Card>
  )
}

const More = ({ href, children }) => <AppLink href={href} className="text-sm font-semibold text-brand-700 hover:underline">{children}</AppLink>

export default function Home({ firstName, attention, events, categories }) {
  const { desk } = usePage().props
  const content = desk.groups.find((g) => g.title === 'Site content')?.items || []
  return (
    <>
      <Head title="Staff dashboard" />
      <DeskTitle title={firstName ? `Welcome, ${firstName}` : 'Staff dashboard'}
        intro={events ? `${events.upcomingCount} upcoming ${events.upcomingCount === 1 ? 'event' : 'events'}, ${events.newRegistrations} new ${events.newRegistrations === 1 ? 'registration' : 'registrations'} in the last 7 days.` : undefined} />

      {categories.length > 0 && (
        <section className="mb-8">
          <h2 className="mb-3 text-lg font-bold">Create an event</h2>
          <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
            {categories.map((c) => {
              const Icon = categoryIcon(c.icon)
              return (
                <AppLink key={c.slug} href={c.url} className="group flex items-center gap-3 rounded-2xl bg-white p-4 shadow-[var(--shadow-card)] transition hover:shadow-[var(--shadow-lift)]">
                  <span className={cx('grid size-11 shrink-0 place-items-center rounded-xl', categoryStyle(c.colour).solid)}><Icon className="size-5" aria-hidden /></span>
                  <span className="min-w-0 flex-1 font-bold">{c.name}</span>
                  <ArrowRight className="size-4 text-stone-400 transition group-hover:translate-x-0.5" aria-hidden />
                </AppLink>
              )
            })}
          </div>
        </section>
      )}

      <div className="grid grid-cols-[minmax(0,1fr)] gap-6 xl:grid-cols-[minmax(0,1.7fr)_minmax(0,1fr)]">
        {events && (
          <div className="space-y-6">
            <Panel title="Coming up" action={<More href={events.url}>All events</More>}>
              {events.upcoming.length ? <EventRows events={events.upcoming} /> : (
                <div className="px-5 pb-6 text-stone-600">
                  <p>Nothing is scheduled.</p>
                  {desk.canCreateEvent && <ButtonLink href={desk.newEventUrl} size="sm" className="mt-3"><CalendarPlus className="size-4" aria-hidden />Create an event</ButtonLink>}
                </div>
              )}
            </Panel>
            {events.drafts.length > 0 && <Panel title="Drafts" action={events.draftCount > events.drafts.length && <More href={`${events.url}?tab=drafts`}>All {events.draftCount} drafts</More>}><EventRows events={events.drafts} /></Panel>}
          </div>
        )}
        <div className="space-y-6">
          <Panel title="Needs attention">
            {attention.length ? (
              <ul className="divide-y divide-line">
                {attention.map((item) => (
                  <li key={item.text}><AppLink href={item.url} className="flex items-start gap-3 px-5 py-3 text-sm font-medium hover:bg-stone-50"><CircleAlert className="mt-0.5 size-4 shrink-0 text-amber-600" aria-hidden /><span className="flex-1">{item.text}</span><ArrowRight className="mt-0.5 size-4 shrink-0 text-stone-400" aria-hidden /></AppLink></li>
                ))}
              </ul>
            ) : <p className="flex items-center gap-2 px-5 pb-5 text-sm text-stone-600"><CircleCheck className="size-4 text-emerald-600" aria-hidden />Nothing is waiting.</p>}
          </Panel>
          {events?.surveys.length > 0 && (
            <Panel title="Surveys open now">
              <ul className="divide-y divide-line">
                {events.surveys.map((s) => (
                  <li key={s.url} className="px-5 py-3 text-sm"><AppLink href={s.url} className="font-bold hover:underline">{s.title}</AppLink><p className="mt-0.5 text-stone-600">{s.answered} of {s.registered} answered. Closes in {timeLeft(s.closes)}.</p></li>
                ))}
              </ul>
            </Panel>
          )}
        </div>
      </div>

      {content.length > 0 && (
        <section className="mt-10">
          <h2 className="mb-3 text-lg font-bold">Edit the site</h2>
          <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
            {content.map((item) => {
              const Icon = staffIcon(item.icon)
              return (
                <AppLink key={item.url} href={item.url} className="flex gap-3.5 rounded-2xl bg-white p-4 shadow-[var(--shadow-card)] transition hover:shadow-[var(--shadow-lift)]">
                  <span className="grid size-10 shrink-0 place-items-center rounded-xl bg-stone-100 text-stone-600"><Icon className="size-5" aria-hidden /></span>
                  <span><span className="block font-bold">{item.label}</span><span className="block text-sm text-stone-600">{item.about}</span></span>
                </AppLink>
              )
            })}
          </div>
        </section>
      )}
    </>
  )
}
Home.layout = staffLayout
