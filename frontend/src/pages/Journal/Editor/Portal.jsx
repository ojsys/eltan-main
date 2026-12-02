import { useState } from 'react'
import { Head, router } from '@inertiajs/react'
import { BookCopy, ChevronLeft, ChevronRight, FilePlus2, FileStack, Search, Settings } from 'lucide-react'
import { AppLink } from '../../../lib/links'
import { formatDate } from '../../../lib/format'
import { Button, cx } from '../../../components/ui'
import JournalLayout, { JCard, JH2 } from '../../../components/journal/JournalLayout'
import { StatusPill } from '../MySubmissions'
import { toneFor } from './Dashboard'

const LANE_TONE = { warn: 'ring-amber-200 bg-amber-50/60', alert: 'ring-red-200 bg-red-50/60', info: 'ring-sky-200 bg-sky-50/50' }
const ADMIN = [
  ['/admin/journal/journalsettings/', 'Journal settings', 'Aims, policies, ISSN, APC, reviews required'],
  ['/admin/journal/section/', 'Sections', null],
  ['/admin/journal/journalrole/', 'Editors', 'Who may work this portal'],
  ['/admin/journal/editorialboardmember/', 'Editorial board', 'The board as readers see it'],
  ['/admin/journal/submission/', 'Submissions', 'Raw records, for corrections'],
  ['/admin/journal/editorialdecision/', 'Decisions', 'The full decision record, searchable'],
]

function Select({ label, value, options, onChange }) {
  return (
    <label className="block">
      <span className="sr-only">{label}</span>
      <select value={value} onChange={(e) => onChange(e.target.value)} className="rounded-full border-0 py-2 pr-8 pl-3.5 text-sm ring-1 ring-stone-300 focus:ring-2 focus:ring-journal">
        <option value="">{label}</option>
        {options.map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}
      </select>
    </label>
  )
}

export default function Portal({ journal, role, isSiteAdmin, totals, lanes, decisions, pagination, filters, choices, statistics: st, events, issues }) {
  const [q, setQ] = useState(filters.q)
  const go = (change) => {
    const next = { ...filters, q, ...change }
    router.get('/jeltan/editor/portal/', Object.fromEntries(Object.entries(next).filter(([, v]) => v)), { preserveState: true, preserveScroll: true })
  }
  const waiting = lanes.reduce((n, l) => n + l.count, 0)

  return (
    <JournalLayout journal={journal}>
      <Head title="Editorial portal" />
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <p className="text-xs font-bold tracking-[0.14em] text-journal-accent uppercase">Editorial portal</p>
          <h1 className="mt-1 font-paper text-3xl font-semibold text-journal">{journal.shortName}</h1>
          {role && <p className="mt-1 text-sm text-stone-500">{role}</p>}
        </div>
        <div className="flex flex-wrap gap-2 text-sm font-semibold">
          <AppLink href="/jeltan/editor/" className="rounded-full px-4 py-2 text-journal ring-1 ring-line hover:bg-white">Queue</AppLink>
          <AppLink href="/jeltan/editor/issues/" className="inline-flex items-center gap-1.5 rounded-full px-4 py-2 text-journal ring-1 ring-line hover:bg-white"><BookCopy className="size-4" />Issues</AppLink>
        </div>
      </div>

      <div className="mt-6 grid grid-cols-2 gap-3 md:grid-cols-4">
        {[['Submissions', totals.submissions], ['In progress', totals.open], ['Published articles', totals.published], ['Waiting on the office', waiting]].map(([k, v]) => (
          <JCard key={k} className="p-4"><p className="font-paper text-3xl font-semibold text-journal">{v}</p><p className="text-xs text-stone-500">{k}</p></JCard>
        ))}
      </div>

      <section aria-labelledby="waiting" className="mt-10">
        <JH2 id="waiting">Waiting on the editorial office</JH2>
        <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
          {lanes.map((lane) => (
            <div key={lane.key} className={cx('rounded-2xl p-5 ring-1', LANE_TONE[lane.tone])}>
              <div className="flex items-start justify-between gap-3">
                <h3 className="font-semibold text-journal">{lane.title}</h3>
                <span className="font-paper text-2xl font-semibold text-journal">{lane.count}</span>
              </div>
              <p className="mt-1 text-xs text-stone-600">{lane.blurb}</p>
              {lane.rows.length ? (
                <ul className="mt-3 space-y-1.5 text-sm">
                  {lane.rows.slice(0, 6).map((r) => (
                    <li key={r.id}><AppLink href={r.url} className="block truncate hover:underline"><span className="font-mono text-xs text-stone-500">{r.manuscriptId}</span> {r.title}</AppLink></li>
                  ))}
                  {lane.rows.length > 6 && <li className="text-xs text-stone-500">and {lane.rows.length - 6} more</li>}
                </ul>
              ) : <p className="mt-3 text-sm text-stone-500">Nothing here.</p>}
            </div>
          ))}
        </div>
      </section>

      <div className="mt-10 grid grid-cols-[minmax(0,1fr)] gap-8 lg:grid-cols-[minmax(0,1fr)_20rem]">
        <section aria-labelledby="decisions" className="min-w-0">
          <JH2 id="decisions">Decision log</JH2>
          <div className="mb-4 flex flex-wrap items-center gap-2">
            <form className="flex items-center gap-2 rounded-full bg-white py-1 pr-1 pl-3.5 ring-1 ring-stone-300" onSubmit={(e) => { e.preventDefault(); go({ page: '' }) }}>
              <Search className="size-4 text-stone-400" aria-hidden />
              <label htmlFor="pq" className="sr-only">Manuscript ID or title</label>
              <input id="pq" value={q} onChange={(e) => setQ(e.target.value)} placeholder="ID or title" className="w-40 bg-transparent text-sm focus:outline-none" />
              <Button type="submit" size="sm" className="h-8 bg-journal shadow-none hover:bg-[#1c3447]">Find</Button>
            </form>
            <Select label="Any decision" value={filters.decision} options={choices.decision} onChange={(v) => go({ decision: v, page: '' })} />
            <Select label="Any section" value={filters.section} options={choices.section} onChange={(v) => go({ section: v, page: '' })} />
            <Select label="Any editor" value={filters.editor} options={choices.editor} onChange={(v) => go({ editor: v, page: '' })} />
          </div>
          <JCard className="overflow-x-auto p-0">
            <table className="w-full min-w-[40rem] text-sm">
              <thead><tr className="border-b border-line text-left text-xs tracking-wide text-stone-500 uppercase">
                {['Manuscript', 'Decision', 'Round', 'Editor', 'Date'].map((h) => <th key={h} className="px-4 py-3 font-semibold">{h}</th>)}
              </tr></thead>
              <tbody className="divide-y divide-line">
                {decisions.length ? decisions.map((d, i) => (
                  <tr key={i}>
                    <td className="max-w-xs px-4 py-3"><AppLink href={d.manuscript.url} className="font-mono text-xs text-journal-accent hover:underline">{d.manuscript.manuscriptId}</AppLink><div className="truncate text-journal">{d.manuscript.title}</div></td>
                    <td className="px-4 py-3"><StatusPill tone={toneFor(d.decisionKey === 'accept' ? 'accepted' : d.decisionKey === 'reject' ? 'rejected' : 'under_review')}>{d.decision}</StatusPill></td>
                    <td className="px-4 py-3">{d.round}</td>
                    <td className="px-4 py-3 text-stone-600">{d.editor || '—'}</td>
                    <td className="px-4 py-3 whitespace-nowrap text-stone-500">{formatDate(d.at)}</td>
                  </tr>
                )) : <tr><td colSpan={5} className="px-4 py-10 text-center text-stone-500">Nothing recorded yet.</td></tr>}
              </tbody>
            </table>
          </JCard>
          {pagination.pages > 1 && (
            <nav className="mt-4 flex items-center justify-center gap-3 text-sm" aria-label="Decision pages">
              {pagination.page > 1 && <Button variant="secondary" size="sm" onClick={() => go({ page: pagination.page - 1 })}><ChevronLeft className="size-4" />Previous</Button>}
              <span className="text-stone-500">Page {pagination.page} of {pagination.pages}</span>
              {pagination.page < pagination.pages && <Button variant="secondary" size="sm" onClick={() => go({ page: pagination.page + 1 })}>Next<ChevronRight className="size-4" /></Button>}
            </nav>
          )}

          <section aria-labelledby="activity" className="mt-10">
            <JH2 id="activity">Recent activity</JH2>
            {events.length ? (
              <ol className="space-y-3">
                {events.map((e, i) => (
                  <li key={i} className="flex gap-3 text-sm">
                    <span className="w-24 shrink-0 text-xs text-stone-500">{formatDate(e.at)}</span>
                    <span><AppLink href={e.url} className="font-mono text-xs text-journal-accent hover:underline">{e.manuscriptId}</AppLink> {e.event}{e.actor && <span className="text-stone-500"> · {e.actor}</span>}</span>
                  </li>
                ))}
              </ol>
            ) : <p className="text-sm text-stone-500">Nothing has happened yet.</p>}
          </section>
        </section>

        <aside className="space-y-5">
          <JCard>
            <h3 id="outcomes" className="font-semibold text-journal">Decisions by outcome</h3>
            {st.total ? (
              <>
                <div className="mt-3 grid grid-cols-2 gap-3 text-center">
                  <div className="rounded-xl bg-[#f7f5f2] py-3"><p className="font-paper text-2xl font-semibold">{st.acceptanceRate ?? '—'}{st.acceptanceRate !== null && '%'}</p><p className="text-xs text-stone-500">Acceptance rate</p></div>
                  <div className="rounded-xl bg-[#f7f5f2] py-3"><p className="font-paper text-2xl font-semibold">{st.medianDays ?? '—'}</p><p className="text-xs text-stone-500">Median days to decision</p></div>
                </div>
                <ul className="mt-4 space-y-2.5">
                  {st.byDecision.map((b) => (
                    <li key={b.label} className="text-sm">
                      <div className="flex justify-between"><span>{b.label}</span><span className="font-semibold">{b.count}</span></div>
                      <div className="mt-1 h-1.5 overflow-hidden rounded-full bg-stone-100"><div className="h-full rounded-full bg-journal" style={{ width: `${b.share}%` }} /></div>
                    </li>
                  ))}
                </ul>
              </>
            ) : <p className="mt-2 text-sm text-stone-500">Nothing recorded yet.</p>}
          </JCard>

          <JCard>
            <h3 id="issues" className="font-semibold text-journal">Issues</h3>
            {issues.length ? (
              <ul className="mt-3 space-y-2 text-sm">
                {issues.map((i) => <li key={i.url} className="flex justify-between"><AppLink href={i.url} className="text-journal hover:underline">{i.label}</AppLink><span className="text-xs text-stone-500">{i.published ? 'Published' : 'Draft'}</span></li>)}
              </ul>
            ) : <p className="mt-2 text-sm text-stone-500">No issues yet.</p>}
            <div className="mt-4 flex gap-2 text-sm font-semibold">
              <AppLink href="/jeltan/editor/issues/new/" className="rounded-full bg-journal px-3.5 py-1.5 text-white">New issue</AppLink>
              <AppLink href="/jeltan/editor/issues/" className="rounded-full px-3.5 py-1.5 text-journal ring-1 ring-line">All issues</AppLink>
            </div>
          </JCard>

          {journal.isChief && (
            <JCard>
              <h3 id="direct" className="font-semibold text-journal">Already reviewed?</h3>
              <p className="mt-2 text-sm text-stone-600">A paper reviewed elsewhere, an invited piece or a back issue goes straight into the published record — no screening, no reviewers, no decision. Your name is recorded against it.</p>
              <div className="mt-4 grid gap-2 text-sm font-semibold">
                <AppLink href="/jeltan/editor/articles/from-document/" className="inline-flex items-center gap-1.5 rounded-full bg-journal px-3.5 py-2 text-white"><FilePlus2 className="size-4" />Generate from a document</AppLink>
                <AppLink href="/jeltan/editor/articles/import/" className="rounded-full px-3.5 py-2 text-center text-journal ring-1 ring-line">Import a batch</AppLink>
                <AppLink href="/jeltan/editor/articles/" className="inline-flex items-center justify-center gap-1.5 rounded-full px-3.5 py-2 text-journal ring-1 ring-line"><FileStack className="size-4" />All articles</AppLink>
              </div>
            </JCard>
          )}

          {isSiteAdmin && (
            <JCard quiet>
              <h3 id="administration" className="flex items-center gap-2 font-semibold text-journal"><Settings className="size-4" />Journal administration</h3>
              <p className="mt-1 text-xs text-stone-500">The records behind the workflow. Changes here apply to the whole journal.</p>
              <ul className="mt-3 space-y-2 text-sm">
                {ADMIN.map(([href, label, hint]) => (
                  <li key={href}><a href={href} className="font-semibold text-journal hover:underline">{label}</a><span className="block text-xs text-stone-500">{hint || `${totals.sections} active — and which are peer reviewed`}</span></li>
                ))}
              </ul>
            </JCard>
          )}
        </aside>
      </div>
    </JournalLayout>
  )
}
