import { useState } from 'react'
import { Head, router } from '@inertiajs/react'
import { ArrowDown, ArrowUp, ExternalLink, Plus, Search } from 'lucide-react'
import { ButtonLink, Card, EmptyState, Input, cx } from '../../components/ui'
import { DeskTitle, Pager, staffLayout } from '../../layouts/StaffLayout'
import { AppLink } from '../../lib/links'
import { staffIcon } from '../../lib/staffIcons'

export default function ContentList({ content, rows, query, searchable, total, page, pages, newUrl }) {
  const [q, setQ] = useState(query)
  const Icon = staffIcon(content.icon)
  const post = (url, data) => router.post(url, { ...data, page }, { forceFormData: true, preserveScroll: true })
  const search = (e) => { e.preventDefault(); router.get(content.url, q.trim() ? { q: q.trim() } : {}) }
  const add = newUrl && <ButtonLink href={newUrl} variant="dark"><Plus className="size-4" aria-hidden />Add a {content.single}</ButtonLink>
  const arrow = 'grid size-7 place-items-center rounded-full text-stone-500 hover:bg-stone-200 hover:text-ink disabled:opacity-25'
  return (
    <>
      <Head title={content.plural} />
      <DeskTitle title={content.plural} intro={content.about}>
        <a href={content.where} target="_blank" rel="noopener noreferrer" className="inline-flex items-center gap-1.5 rounded-full px-3 py-2 text-sm font-semibold text-stone-600 hover:bg-stone-100">See the page<ExternalLink className="size-4" aria-hidden /></a>
        {(total > 0 || query) && add}
      </DeskTitle>
      {searchable && (query || total > 8) && <form onSubmit={search} role="search" className="mb-4 max-w-sm"><Input icon={Search} type="search" aria-label={`Search ${content.plural}`} placeholder="Search" value={q} onChange={(e) => setQ(e.target.value)} /></form>}
      {rows.length ? (
        <Card className="overflow-hidden">
          <ul className="divide-y divide-line">
            {rows.map((row, i) => (
              <li key={row.id} className="relative flex items-center gap-4 px-4 py-3 hover:bg-stone-50 sm:px-5">
                {row.moveUrl && (
                  <span className="relative z-10 flex shrink-0 flex-col">
                    <button type="button" className={arrow} disabled={i === 0 && page === 1} aria-label={`Move ${row.title} up`} onClick={() => post(row.moveUrl, { direction: 'up' })}><ArrowUp className="size-4" /></button>
                    <button type="button" className={arrow} disabled={i === rows.length - 1 && page === pages} aria-label={`Move ${row.title} down`} onClick={() => post(row.moveUrl, { direction: 'down' })}><ArrowDown className="size-4" /></button>
                  </span>
                )}
                {row.image ? <img src={row.image} alt="" className="size-12 shrink-0 rounded-xl bg-stone-100 object-cover" loading="lazy" />
                  : <span className="grid size-12 shrink-0 place-items-center rounded-xl bg-stone-100 text-stone-400"><Icon className="size-5" aria-hidden /></span>}
                <div className={cx('min-w-0 flex-1', row.live === false && 'opacity-60')}>
                  {row.url ? <AppLink href={row.url} className="block truncate font-bold after:absolute after:inset-0">{row.title}</AppLink> : <span className="block truncate font-bold">{row.title}</span>}
                  {row.subtitle && <span className="block truncate text-sm text-stone-600">{row.subtitle}</span>}
                </div>
                {row.live !== null && (
                  <button type="button" role="switch" aria-checked={row.live} disabled={!row.showUrl} aria-label={`${row.title}: ${content.liveLabels[0]}`} onClick={() => post(row.showUrl, { live: row.live ? '0' : '1' })}
                    className="relative z-10 flex shrink-0 items-center gap-2 rounded-full px-2 py-1 text-sm font-medium text-stone-600 hover:bg-stone-200/70">
                    <span className="hidden sm:inline">{content.liveLabels[row.live ? 0 : 1]}</span>
                    <span className={cx('flex h-5 w-9 items-center rounded-full p-0.5 transition', row.live ? 'bg-emerald-600' : 'bg-stone-300')}><span className={cx('size-4 rounded-full bg-white transition', row.live && 'translate-x-4')} /></span>
                  </button>
                )}
              </li>
            ))}
          </ul>
        </Card>
      ) : <EmptyState icon={Icon} title={query ? `Nothing matches “${query}”` : 'Nothing here yet'} action={!query && add} />}
      <Pager page={page} pages={pages} href={(n) => `${content.url}?${new URLSearchParams(query ? { q: query, page: n } : { page: n })}`} />
    </>
  )
}
ContentList.layout = staffLayout
