import { useState } from 'react'
import { Head, router } from '@inertiajs/react'
import { BookOpenCheck, Eye, EyeOff, Hammer, Trash2 } from 'lucide-react'
import { AppLink } from '../../../lib/links'
import { formatDate } from '../../../lib/format'
import { Button } from '../../../components/ui'
import DjangoForm from '../../../components/DjangoForm'
import JournalLayout, { JCard, JH2, JTitle } from '../../../components/journal/JournalLayout'
import { StatusPill } from '../MySubmissions'

const post = (url, data = {}, confirm) => { if (!confirm || window.confirm(confirm)) router.post(url, data, { preserveScroll: true, forceFormData: true }) }

function Order({ issue }) {
  const [order, setOrder] = useState(Object.fromEntries(issue.articles.map((a) => [a.id, String(a.order)])))
  if (!issue.articles.length) return <p className="text-sm text-stone-500">No articles have been assigned to this issue yet. Assign them from each accepted manuscript’s publish page.</p>
  return (
    <form onSubmit={(e) => { e.preventDefault(); post(issue.urls.order, Object.fromEntries(Object.entries(order).map(([id, v]) => [`order_${id}`, v]))) }}>
      <p className="mb-4 text-sm text-stone-600">Change the numbers to reorder, then save. Pages follow this order when the booklet is built. Only published articles go into the booklet.</p>
      <ul className="divide-y divide-line">
        {issue.articles.map((a) => (
          <li key={a.id} className="flex items-start gap-4 py-3">
            <input type="number" min="1" value={order[a.id]} onChange={(e) => setOrder((o) => ({ ...o, [a.id]: e.target.value }))} aria-label={`Position of ${a.title}`}
              className="w-16 shrink-0 rounded-lg border-0 px-2 py-1.5 text-center ring-1 ring-stone-300 focus:ring-2 focus:ring-journal" />
            <div className="min-w-0 text-sm">
              <p className="font-semibold text-journal">{a.title}</p>
              <p className="text-xs text-stone-500">{a.section && `${a.section} · `}{a.authors}{a.pages && ` · pp. ${a.pages}`}</p>
              <p className="mt-1 flex flex-wrap gap-2">
                {!a.published && <StatusPill tone="closed">Not published — left out of the booklet</StatusPill>}
                {a.ownPages && <span title={a.typesetNote}><StatusPill tone="action">Author’s own pages — will not match the booklet’s type</StatusPill></span>}
              </p>
            </div>
          </li>
        ))}
      </ul>
      <Button type="submit" size="sm" className="mt-4 bg-journal shadow-none hover:bg-[#1c3447]">Save order</Button>
    </form>
  )
}

export default function Issue({ journal, form, action, issue }) {
  const chief = journal.isChief
  const b = issue?.booklet
  return (
    <JournalLayout journal={journal}>
      <Head title={issue ? `Edit ${issue.label}` : 'Create an issue'} />
      <AppLink href="/jeltan/editor/issues/" className="text-sm font-semibold text-stone-500 hover:text-journal-accent">← All issues</AppLink>
      <JTitle className="mt-2">{issue ? `Edit ${issue.label}` : 'Create an issue'}</JTitle>
      <p className="mt-2 text-stone-600">An issue stays invisible to the public until it is marked published.</p>
      <div className={issue ? 'mt-8 grid grid-cols-[minmax(0,1fr)] gap-8 lg:grid-cols-[minmax(0,1fr)_22rem]' : 'mt-8 max-w-3xl'}>
        <div className="min-w-0 space-y-8">
          <JCard className="sm:p-8"><DjangoForm action={action} submit="Save" parts={[{ form }]} /></JCard>
          {issue && <JCard className="sm:p-8"><JH2>Articles in this issue</JH2><Order issue={issue} /></JCard>}
        </div>
        {issue && (
          <aside>
            <JCard>
              <h2 className="flex items-center gap-2 font-semibold text-journal"><BookOpenCheck className="size-5" />Issue booklet</h2>
              <p className="mt-2 text-sm text-stone-600">The whole issue as one PDF: cover, title page, imprint, aims and scope, editorial board, contents, editorial, then every published article in order. Building it also {issue.autoPaginate ? 'numbers the pages through the issue in that order, re-rendering any article whose page range changes.' : 'prints the page numbers typed in for each article on its PDF (automatic pagination is off for this issue).'}</p>
              <div className="mt-4 rounded-xl bg-[#f7f5f2] p-3 text-sm">
                {b ? (
                  <>
                    <p className="flex flex-wrap gap-2">
                      <StatusPill tone={b.stale ? 'action' : 'good'}>{b.stale ? 'Out of date' : 'Built'}</StatusPill>
                      <StatusPill tone={b.public ? 'progress' : 'closed'}>{b.public ? 'Shown to readers' : 'Hidden from readers'}</StatusPill>
                    </p>
                    {b.stale && <p className="mt-2 text-xs text-amber-800">An article has changed since this booklet was built.</p>}
                    <p className="mt-2 text-xs text-stone-500">{formatDate(b.builtAt, { day: 'numeric', month: 'short', year: 'numeric', hour: '2-digit', minute: '2-digit' })} · {b.note} · downloaded {b.downloads} time{b.downloads === 1 ? '' : 's'}</p>
                    {b.public && !issue.published && <p className="mt-2 text-xs text-stone-600">The issue is not published yet, so readers will see the booklet once it is.</p>}
                  </>
                ) : <StatusPill tone="closed">Not built yet</StatusPill>}
              </div>
              <div className="mt-4 grid gap-2">
                {chief && <Button size="sm" className="bg-journal shadow-none hover:bg-[#1c3447]" onClick={() => post(issue.urls.build)}><Hammer className="size-4" />{b ? 'Rebuild booklet' : 'Build booklet'}</Button>}
                {b && <a href={b.previewUrl} target="_blank" rel="noopener noreferrer" className="inline-flex items-center justify-center gap-1.5 rounded-full px-4 py-2 text-sm font-semibold text-journal ring-1 ring-line">Open booklet</a>}
                {b && chief && (b.public
                  ? <Button size="sm" variant="secondary" onClick={() => post(issue.urls.visibility, { public: '0' })}><EyeOff className="size-4" />Hide from readers</Button>
                  : <Button size="sm" variant="secondary" onClick={() => post(issue.urls.visibility, { public: '1' })}><Eye className="size-4" />Show to readers</Button>)}
                {b && chief && <Button size="sm" variant="ghost" className="text-red-700 hover:bg-red-50" onClick={() => post(issue.urls.delete, {}, 'Delete this booklet? Readers will no longer be able to download it.')}><Trash2 className="size-4" />Delete booklet</Button>}
              </div>
              <p className="mt-4 text-xs text-stone-500">{chief ? 'A newly built booklet is hidden from readers. Open it, check it, then choose "Show to readers".' : 'Building the booklet can change published page numbers, so it is done by the Editor-in-Chief.'}</p>
              <p className="mt-2 text-xs text-stone-500">{issue.hasCover ? 'The uploaded cover image is used as the front cover.' : 'No cover image is uploaded, so a JELTAN cover is generated. Upload an A4 portrait image to use your own.'}</p>
            </JCard>
          </aside>
        )}
      </div>
    </JournalLayout>
  )
}
