import { useState } from 'react'
import { Head, router } from '@inertiajs/react'
import { ChevronLeft, ChevronRight, MapPin, BookOpen, Search, Tag, UserSearch, X } from 'lucide-react'
import { Button, ButtonLink, Card, cx } from '../../components/ui'
import NetworkLayout from '../../components/profiles/NetworkLayout'
import PersonCard from '../../components/profiles/PersonCard'

function FilterSelect({ icon: Icon, label, value, options, onChange }) {
  return (
    <label className={cx('relative inline-flex items-center gap-1.5 rounded-full py-2 pr-3 pl-3.5 text-sm font-semibold ring-1 transition',
      value ? 'bg-ink text-white ring-ink' : 'bg-white text-ink ring-stone-300 hover:ring-brand-400')}>
      <Icon className={cx('size-4', value ? 'text-white' : 'text-stone-400')} aria-hidden />
      <span className="sr-only">{label}</span>
      <select value={value} onChange={(e) => onChange(e.target.value)} className="max-w-[11rem] cursor-pointer appearance-none bg-transparent pr-1 focus:outline-none">
        <option value="">{label}</option>
        {options.map((o) => <option key={o.value} value={o.value} className="text-ink">{o.label}</option>)}
      </select>
    </label>
  )
}

export default function Directory({ side, people, total, pagination, filters, filtered, states, levels, canConnect }) {
  const [q, setQ] = useState(filters.q)
  const [spec, setSpec] = useState(filters.specialization)
  const go = (change = {}) => {
    const next = { ...filters, q, specialization: spec, ...change }
    router.get('/members/directory/', Object.fromEntries(Object.entries(next).filter(([, v]) => v)), { preserveState: true, preserveScroll: true })
  }

  return (
    <>
      <Head title="Find colleagues" />
      <NetworkLayout side={side} active="directory">
        <Card className="p-5 sm:p-6">
          <h1 className="text-2xl font-extrabold tracking-tight">Find colleagues</h1>
          <p className="mt-1 text-stone-600">English language teachers and lecturers across Nigeria</p>
          {side.me && !side.me.published && (
            <ButtonLink href={side.me.url} size="sm" className="mt-4">Publish my eProfile to appear here</ButtonLink>
          )}
          <form role="search" onSubmit={(e) => { e.preventDefault(); go({ page: '' }) }}
            className="mt-5 flex items-center gap-2 rounded-full bg-stone-50 py-1.5 pr-1.5 pl-4 ring-1 ring-stone-300 focus-within:bg-white focus-within:ring-2 focus-within:ring-brand-500">
            <Search className="size-5 text-stone-400" aria-hidden />
            <label htmlFor="dir-q" className="sr-only">Search by name, school or specialization</label>
            <input id="dir-q" type="search" value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search by name, school or specialization"
              className="min-w-0 flex-1 bg-transparent py-1.5 focus:outline-none" />
            <Button type="submit" size="sm">Search</Button>
          </form>
          <div className="mt-4 flex flex-wrap items-center gap-2">
            <FilterSelect icon={MapPin} label="Any state" value={filters.state} options={states} onChange={(v) => go({ state: v, page: '' })} />
            <FilterSelect icon={BookOpen} label="Any level" value={filters.level} options={levels} onChange={(v) => go({ level: v, page: '' })} />
            <label className={cx('inline-flex items-center gap-1.5 rounded-full py-2 pr-3 pl-3.5 text-sm ring-1', spec ? 'ring-ink' : 'ring-stone-300')}>
              <Tag className="size-4 text-stone-400" aria-hidden /><span className="sr-only">Specialization</span>
              <input value={spec} onChange={(e) => setSpec(e.target.value)} onKeyDown={(e) => { if (e.key === 'Enter') { e.preventDefault(); go({ page: '' }) } }}
                onBlur={() => spec !== filters.specialization && go({ page: '' })} placeholder="Specialization" className="w-32 bg-transparent font-semibold focus:outline-none" />
            </label>
            {filtered && (
              <button type="button" onClick={() => { setQ(''); setSpec(''); router.get('/members/directory/') }}
                className="inline-flex items-center gap-1 rounded-full px-3 py-2 text-sm font-semibold text-stone-500 hover:bg-stone-100"><X className="size-4" aria-hidden />Clear all</button>
            )}
          </div>
        </Card>

        <p className="px-1 text-sm font-semibold text-stone-500">{filtered ? `${total} result${total === 1 ? '' : 's'}` : `${total} member${total === 1 ? '' : 's'} on eProfiles`}</p>

        {people.length ? (
          <div className="grid grid-cols-2 gap-3 sm:gap-4 md:grid-cols-3 xl:grid-cols-4">
            {people.map((person) => <PersonCard key={person.username} person={person} canConnect={canConnect} />)}
          </div>
        ) : (
          <Card className="flex flex-col items-center p-10 text-center">
            <UserSearch className="size-10 text-brand-400" aria-hidden />
            <p className="mt-3 text-lg font-bold">No one matches that search</p>
            <p className="mt-1 text-stone-600">Try fewer words, or clear a filter.</p>
          </Card>
        )}

        {pagination.pages > 1 && (
          <nav aria-label="Pages" className="flex items-center justify-center gap-3 py-2 text-sm text-stone-600">
            {pagination.page > 1 && <Button variant="secondary" size="sm" onClick={() => go({ page: pagination.page - 1 })}><ChevronLeft className="size-4" aria-hidden />Previous</Button>}
            <span>Page {pagination.page} of {pagination.pages}</span>
            {pagination.page < pagination.pages && <Button variant="secondary" size="sm" onClick={() => go({ page: pagination.page + 1 })}>Next<ChevronRight className="size-4" aria-hidden /></Button>}
          </nav>
        )}
      </NetworkLayout>
    </>
  )
}
