import { useState } from 'react'
import { Head, router } from '@inertiajs/react'
import { FilePlus2, PenLine, Search, Upload } from 'lucide-react'
import { AppLink } from '../../../lib/links'
import { formatDate } from '../../../lib/format'
import { Button, cx } from '../../../components/ui'
import JournalLayout, { JCard, JTitle } from '../../../components/journal/JournalLayout'
import { StatusPill } from '../MySubmissions'

const VIEWS = [['all', 'All articles'], ['published', 'Public'], ['draft', 'Staged, not public'], ['online_first', 'Online first'], ['direct', 'Loaded by hand']]

export default function Articles({ journal, articles, counts, view, search }) {
  const [q, setQ] = useState(search)
  const go = (change) => router.get('/jeltan/editor/articles/', Object.fromEntries(Object.entries({ show: view, q, ...change }).filter(([, v]) => v && v !== 'all')), { preserveState: true })
  return (
    <JournalLayout journal={journal}>
      <Head title="Articles" />
      <p className="text-xs font-bold tracking-[0.14em] text-journal-accent uppercase">Editorial</p>
      <div className="mt-1 flex flex-wrap items-end justify-between gap-4">
        <div><JTitle>Articles</JTitle><p className="mt-2 text-stone-600">Everything in the published record, and everything staged to go into it.</p></div>
        <div className="flex flex-wrap gap-2 text-sm font-semibold">
          <AppLink href="/jeltan/editor/articles/new/" className="inline-flex items-center gap-1.5 rounded-full px-4 py-2 text-journal ring-1 ring-line hover:bg-white"><PenLine className="size-4" />Enter one by hand</AppLink>
          <AppLink href="/jeltan/editor/articles/import/" className="inline-flex items-center gap-1.5 rounded-full px-4 py-2 text-journal ring-1 ring-line hover:bg-white"><Upload className="size-4" />Import a batch</AppLink>
          <AppLink href="/jeltan/editor/articles/from-document/" className="inline-flex items-center gap-1.5 rounded-full bg-journal px-4 py-2 text-white"><FilePlus2 className="size-4" />Generate from a document</AppLink>
        </div>
      </div>
      <div className="mt-6 grid grid-cols-2 gap-3 md:grid-cols-4">
        {[['all', 'Articles in total'], ['published', 'Public'], ['draft', 'Staged, not public'], ['direct', 'Loaded by hand']].map(([k, label]) => (
          <JCard key={k} className={cx('p-4', k === 'draft' && counts.draft > 0 && 'bg-amber-50 ring-amber-200')}><p className="font-paper text-3xl font-semibold text-journal">{counts[k]}</p><p className="text-xs text-stone-500">{label}</p></JCard>
        ))}
      </div>
      <div className="mt-6 flex flex-wrap items-center gap-2">
        <form role="search" aria-label="Find an article" className="flex items-center gap-2 rounded-full bg-white py-1 pr-1 pl-3.5 ring-1 ring-stone-300" onSubmit={(e) => { e.preventDefault(); go({}) }}>
          <Search className="size-4 text-stone-400" aria-hidden />
          <label htmlFor="aq" className="sr-only">Search</label>
          <input id="aq" value={q} onChange={(e) => setQ(e.target.value)} placeholder="Title, DOI or author" className="w-52 bg-transparent text-sm focus:outline-none" />
          <Button type="submit" size="sm" className="h-8 bg-journal shadow-none hover:bg-[#1c3447]">Search</Button>
        </form>
        {VIEWS.map(([value, label]) => (
          <button key={value} type="button" aria-pressed={view === value} onClick={() => go({ show: value })}
            className={cx('rounded-full px-3.5 py-1.5 text-sm font-semibold', view === value ? 'bg-journal text-white' : 'text-stone-600 hover:bg-white')}>{label}</button>
        ))}
      </div>
      <JCard className="mt-4 overflow-x-auto p-0">
        <table className="w-full min-w-[52rem] text-sm">
          <thead><tr className="border-b border-line text-left text-xs tracking-wide text-stone-500 uppercase">{['Article', 'Section', 'Issue', 'Pages', 'Route', 'Status', ''].map((h) => <th key={h} className="px-4 py-3 font-semibold">{h}</th>)}</tr></thead>
          <tbody className="divide-y divide-line">
            {articles.length ? articles.map((a) => (
              <tr key={a.url}>
                <td className="max-w-md px-4 py-3"><AppLink href={a.url} className="font-medium text-journal hover:underline">{a.title}</AppLink><div className="truncate text-xs text-stone-500">{a.authors || 'No authors listed'}{a.publishedAt ? ` · ${formatDate(a.publishedAt)}` : ''}</div></td>
                <td className="px-4 py-3 text-stone-600">{a.section || '—'}</td>
                <td className="px-4 py-3 text-stone-600">{a.issue || '—'}</td>
                <td className="px-4 py-3 text-stone-600">{a.pages || '—'}</td>
                <td className="px-4 py-3"><StatusPill tone={a.reviewedHere ? 'progress' : 'closed'}>{a.reviewedHere ? 'Reviewed here' : 'Loaded by hand'}</StatusPill></td>
                <td className="px-4 py-3"><StatusPill tone={a.published ? 'good' : 'action'}>{a.published ? 'Public' : 'Staged'}</StatusPill></td>
                <td className="px-4 py-3 text-right whitespace-nowrap">
                  {a.checkUrl && <AppLink href={a.checkUrl} className="mr-2 rounded-full bg-journal px-3 py-1 text-xs font-semibold text-white">Check &amp; publish</AppLink>}
                  <AppLink href={a.url} className="mr-2 text-xs font-semibold text-journal-accent hover:underline">Edit</AppLink>
                  {a.viewUrl ? <AppLink href={a.viewUrl} className="text-xs font-semibold text-stone-600 hover:underline">View</AppLink>
                    : <a href={a.galleyUrl} className="text-xs font-semibold text-stone-600 hover:underline">Galley</a>}
                </td>
              </tr>
            )) : <tr><td colSpan={7} className="px-4 py-10 text-center text-stone-500">No articles match.</td></tr>}
          </tbody>
        </table>
      </JCard>
    </JournalLayout>
  )
}
