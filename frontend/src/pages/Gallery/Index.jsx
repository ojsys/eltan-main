import { Head, router } from '@inertiajs/react'
import { Images, Pencil, Plus } from 'lucide-react'
import { formatDate } from '../../lib/format'
import { AppLink } from '../../lib/links'
import { Badge, ButtonLink, Container, EmptyState, PageHero, cx } from '../../components/ui'

export default function Index({ albums, types, years, filters, canManage, adminUrl }) {
  const go = (change) => router.get('/gallery/', Object.fromEntries(Object.entries({ ...filters, ...change }).filter(([, v]) => v)), { preserveState: true, preserveScroll: true })
  const chip = (on) => cx('rounded-full px-3.5 py-1.5 text-sm font-semibold', on ? 'bg-ink text-white' : 'text-stone-600 hover:bg-white')
  return (
    <>
      <Head title="Gallery" />
      <PageHero eyebrow="Gallery" title="Moments from ELTAN" intro="Photos from our conferences, workshops and events across the country.">
        {canManage && <ButtonLink href={adminUrl} variant="secondary" className="mt-6"><Plus className="size-4" aria-hidden />New album</ButtonLink>}
      </PageHero>
      <Container className="py-10">
        {(types.length > 0 || years.length > 1) && (
          <div className="mb-8 flex flex-wrap items-center gap-1.5">
            <button type="button" aria-pressed={!filters.type} onClick={() => go({ type: '' })} className={chip(!filters.type)}>All events</button>
            {types.map((t) => <button key={t.slug} type="button" aria-pressed={filters.type === t.slug} onClick={() => go({ type: t.slug })} className={chip(filters.type === t.slug)}>{t.name}</button>)}
            {years.length > 1 && (
              <>
                <label htmlFor="ga-year" className="sr-only">Year</label>
                <select id="ga-year" value={filters.year} onChange={(e) => go({ year: e.target.value })} className="ml-auto rounded-full border-0 bg-white py-1.5 pr-8 pl-4 text-sm ring-1 ring-stone-300 focus:ring-2 focus:ring-brand-500">
                  <option value="">Every year</option>
                  {years.map((y) => <option key={y} value={String(y)}>{y}</option>)}
                </select>
              </>
            )}
          </div>
        )}
        {albums.length ? (
          <div className="grid gap-6 sm:grid-cols-2 lg:grid-cols-3">
            {albums.map((a) => (
              <div key={a.url} className="group relative">
                <AppLink href={a.url} className="block">
                  <div className="relative aspect-[4/3] overflow-hidden rounded-[var(--radius-card)] bg-stone-200">
                    {a.cover ? <img src={a.cover} alt="" loading="lazy" className="size-full object-cover transition duration-500 group-hover:scale-105" /> : <Images className="absolute inset-0 m-auto size-10 text-stone-400" aria-hidden />}
                    <div aria-hidden className="absolute inset-0 bg-gradient-to-t from-black/70 via-black/0 to-black/0" />
                    <div className="absolute inset-x-0 bottom-0 p-4 text-white">
                      <p className="text-xs font-semibold text-white/75">{formatDate(a.date, { month: 'long', year: 'numeric' })}{a.category && ` · ${a.category}`}</p>
                      <p className="mt-0.5 text-lg leading-snug font-bold">{a.title}</p>
                    </div>
                    <Badge tone="dark" className="absolute top-3 right-3"><Images className="size-3" aria-hidden />{a.count}</Badge>
                    {!a.published && <Badge className="absolute top-3 left-3">Not published</Badge>}
                  </div>
                </AppLink>
                {a.manageUrl && <AppLink href={a.manageUrl} className="absolute top-3 left-1/2 hidden -translate-x-1/2 items-center gap-1 rounded-full bg-white/90 px-3 py-1 text-xs font-semibold group-hover:inline-flex"><Pencil className="size-3" aria-hidden />Manage</AppLink>}
              </div>
            ))}
          </div>
        ) : <EmptyState icon={Images} title="No albums here yet">{filters.type || filters.year ? 'Try another event type or year.' : 'Photos will appear here after our next event.'}</EmptyState>}
      </Container>
    </>
  )
}
