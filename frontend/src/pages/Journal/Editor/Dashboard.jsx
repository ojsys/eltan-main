import { Head, router } from '@inertiajs/react'
import { BarChart3, BookCopy, FileStack } from 'lucide-react'
import { AppLink } from '../../../lib/links'
import { formatDate } from '../../../lib/format'
import { cx } from '../../../components/ui'
import JournalLayout, { JCard, JTitle } from '../../../components/journal/JournalLayout'
import { StatusPill } from '../MySubmissions'

const FILTERS = [['open', 'In progress'], ['mine', 'Assigned to me'], ['submitted', 'Needs screening'], ['editorial_screening', 'Needs decision'], ['under_review', 'Under review'], ['accepted', 'Accepted'], ['all', 'All']]

export function toneFor(status) {
  if (['submitted', 'editorial_screening', 'resubmitted'].includes(status)) return 'action'
  if (['published', 'accepted'].includes(status)) return 'good'
  if (['desk_rejected', 'rejected', 'withdrawn'].includes(status)) return 'closed'
  return 'progress'
}

export default function Dashboard({ journal, submissions, counts, filter }) {
  const tiles = [
    ['awaiting_screening', 'Awaiting screening', 'submitted'], ['awaiting_decision', 'Awaiting decision', 'editorial_screening'],
    ['under_review', 'Under peer review', 'under_review'], ['awaiting_revision', 'With the author', null],
    ['in_production', 'Accepted / in production', 'accepted'], ['overdue_reviews', 'Overdue reviews', 'under_review'],
  ]
  const go = (value) => router.get('/jeltan/editor/', { status: value }, { preserveState: true, preserveScroll: true })
  return (
    <JournalLayout journal={journal}>
      <Head title="Editorial office" />
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div><JTitle>Editorial office</JTitle><p className="mt-2 text-stone-600">Everything in the pipeline, and who it is waiting on.</p></div>
        <div className="flex flex-wrap gap-2 text-sm font-semibold">
          <AppLink href="/jeltan/editor/issues/" className="inline-flex items-center gap-1.5 rounded-full px-4 py-2 text-journal ring-1 ring-line hover:bg-white"><BookCopy className="size-4" aria-hidden />Issues</AppLink>
          {journal.isChief && <AppLink href="/jeltan/editor/articles/" className="inline-flex items-center gap-1.5 rounded-full px-4 py-2 text-journal ring-1 ring-line hover:bg-white"><FileStack className="size-4" aria-hidden />Articles</AppLink>}
          <AppLink href="/jeltan/editor/portal/" className="inline-flex items-center gap-1.5 rounded-full bg-journal px-4 py-2 text-white"><BarChart3 className="size-4" aria-hidden />Portal</AppLink>
        </div>
      </div>
      <div className="mt-8 grid grid-cols-2 gap-3 md:grid-cols-3 xl:grid-cols-6">
        {tiles.map(([key, label, f]) => (
          <button key={key} type="button" disabled={!f} onClick={() => f && go(f)}
            className={cx('rounded-2xl bg-white p-4 text-left ring-1 ring-line transition', f && 'hover:ring-journal-accent', key === 'overdue_reviews' && counts[key] > 0 && 'bg-red-50 ring-red-200')}>
            <p className="font-paper text-3xl font-semibold text-journal">{counts[key]}</p>
            <p className="mt-1 text-xs font-medium text-stone-500">{label}</p>
          </button>
        ))}
      </div>
      <nav aria-label="Filter submissions" className="mt-8 flex gap-1 overflow-x-auto [scrollbar-width:none]">
        {FILTERS.map(([value, label]) => (
          <button key={value} type="button" aria-pressed={filter === value} onClick={() => go(value)}
            className={cx('rounded-full px-4 py-1.5 text-sm font-semibold whitespace-nowrap', filter === value ? 'bg-journal text-white' : 'text-stone-600 hover:bg-white')}>{label}</button>
        ))}
      </nav>
      <JCard className="mt-4 overflow-x-auto p-0">
        <table className="w-full min-w-[56rem] text-sm">
          <thead><tr className="border-b border-line text-left text-xs tracking-wide text-stone-500 uppercase">
            {['ID', 'Title', 'Section', 'Status', 'Round', 'Reviews', 'Editor', 'Submitted'].map((h) => <th key={h} className="px-4 py-3 font-semibold">{h}</th>)}
          </tr></thead>
          <tbody className="divide-y divide-line">
            {submissions.length ? submissions.map((s) => (
              <tr key={s.id} className="hover:bg-[#fbfaf8]">
                <td className="px-4 py-3 font-mono text-xs"><AppLink href={s.url} className="text-journal-accent hover:underline">{s.manuscriptId}</AppLink></td>
                <td className="max-w-md px-4 py-3"><AppLink href={s.url} className="font-medium text-journal hover:underline">{s.title}</AppLink><div className="truncate text-xs text-stone-500">{s.authors}</div></td>
                <td className="px-4 py-3 text-stone-600">{s.section}</td>
                <td className="px-4 py-3"><StatusPill tone={toneFor(s.statusKey)}>{s.status}</StatusPill></td>
                <td className="px-4 py-3">{s.round}</td>
                <td className="px-4 py-3">{s.reviews}</td>
                <td className="px-4 py-3 text-stone-600">{s.editor || '—'}</td>
                <td className="px-4 py-3 whitespace-nowrap text-stone-500">{formatDate(s.submittedAt)}</td>
              </tr>
            )) : <tr><td colSpan={8} className="px-4 py-12 text-center text-stone-500">Nothing here.</td></tr>}
          </tbody>
        </table>
      </JCard>
    </JournalLayout>
  )
}
