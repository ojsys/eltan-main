import { Head } from '@inertiajs/react'
import { ArrowRight, Award, CalendarDays, MapPin } from 'lucide-react'
import { formatDate, formatRange } from '../../lib/format'
import { AppLink } from '../../lib/links'
import { Badge, ButtonLink, Card, Container, EmptyState, PageHero, SectionHeader } from '../../components/ui'

export default function List({ active, past, lookupUrl }) {
  return (
    <>
      <Head title="Conferences" />
      <PageHero eyebrow="Conferences" title="The ELTAN annual conference" intro="Teachers, researchers and teacher educators from across Nigeria and beyond, gathered each year to share what works in English language teaching." />
      <Container className="py-12 sm:py-16">
        {active ? (
          <Card className="grid overflow-hidden lg:grid-cols-[minmax(0,1.1fr)_minmax(0,1fr)]">
            <div className="relative min-h-64 bg-gradient-to-br from-brand-400 to-brand-800">
              {active.image && <img src={active.image} alt="" className="absolute inset-0 size-full object-cover" onError={(e) => { e.currentTarget.style.display = 'none' }} />}
              <Badge tone="dark" className="absolute top-4 left-4">Upcoming</Badge>
            </div>
            <div className="flex flex-col p-6 sm:p-10">
              <h2 className="text-2xl font-extrabold tracking-tight text-balance sm:text-3xl">{active.title}</h2>
              {active.theme && <p className="mt-3 text-lg text-stone-600 italic">“{active.theme}”</p>}
              <p className="mt-5 space-y-1.5 text-stone-600">
                <span className="flex items-center gap-2"><CalendarDays className="size-4 text-brand-500" aria-hidden />{formatRange(active.start, active.end)}</span>
                <span className="flex items-center gap-2"><MapPin className="size-4 text-brand-500" aria-hidden />{active.venue}</span>
              </p>
              <div className="mt-auto flex flex-wrap items-center gap-3 pt-8">
                <ButtonLink href={active.url}>{active.open ? 'Details and registration' : 'Conference details'}<ArrowRight className="size-4" aria-hidden /></ButtonLink>
                {!active.open && <Badge tone="neutral">Registration closed</Badge>}
              </div>
            </div>
          </Card>
        ) : !past.length && <EmptyState icon={CalendarDays} title="No conference is scheduled yet">The next conference will be announced here.</EmptyState>}

        {past.length > 0 && (
          <div className="mt-16">
            <SectionHeader eyebrow="Archive" title="Past conferences" align="left" action={<ButtonLink href={lookupUrl} variant="secondary" size="sm"><Award className="size-4" aria-hidden />Get a certificate</ButtonLink>} />
            <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
              {past.map((c) => (
                <AppLink key={c.id} href={c.url} className="group">
                  <Card interactive className="h-full p-5">
                    <p className="text-xs font-bold tracking-wide text-brand-600 uppercase">{formatDate(c.start, { month: 'long', year: 'numeric' })}</p>
                    <p className="mt-1.5 font-bold group-hover:text-brand-700">{c.title}</p>
                    {c.theme && <p className="mt-1 line-clamp-2 text-sm text-stone-600">{c.theme}</p>}
                    <p className="mt-3 text-xs text-stone-500">{c.venue}</p>
                  </Card>
                </AppLink>
              ))}
            </div>
          </div>
        )}
      </Container>
    </>
  )
}
