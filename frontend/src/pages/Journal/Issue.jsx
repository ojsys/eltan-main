import { Head } from '@inertiajs/react'
import { Download } from 'lucide-react'
import { AppLink } from '../../lib/links'
import { formatDate } from '../../lib/format'
import { Html } from '../../components/ui'
import JournalLayout, { Deflist, Entry, JCard, JH2 } from '../../components/journal/JournalLayout'
import { IssueCover } from './Issues'

export default function Issue({ journal, issue, articles }) {
  return (
    <JournalLayout journal={journal}>
      <Head title={`${issue.label} — ${journal.name}`} />
      <div className="grid grid-cols-[minmax(0,1fr)] gap-10 lg:grid-cols-[minmax(0,1fr)_18rem]">
        <div className="min-w-0">
          <p className="text-xs font-bold tracking-[0.14em] text-journal-accent uppercase">{issue.label}</p>
          <h1 className="mt-2 font-paper text-3xl font-semibold tracking-tight text-journal sm:text-4xl">{issue.title || `Volume ${issue.volume}, Number ${issue.number}`}</h1>
          <p className="mt-3 flex gap-4 text-sm text-stone-500">
            {issue.publishedAt && <span>Published {formatDate(issue.publishedAt, { month: 'long', year: 'numeric' })}</span>}
            <span>{articles.length} article{articles.length === 1 ? '' : 's'}</span>
          </p>
          {issue.description && <Html bare html={issue.description} className="paper-prose mt-5" />}
          <JH2 className="mt-10">Table of contents</JH2>
          <JCard>
            {articles.length ? articles.map((a) => <Entry key={a.url} article={a} />) : <p className="text-stone-500">This issue has no published articles yet.</p>}
          </JCard>
        </div>
        <aside className="space-y-5 lg:sticky lg:top-24 lg:self-start">
          <IssueCover issue={issue} className="aspect-[3/4] shadow-[var(--shadow-lift)]" />
          {issue.bookletUrl && (
            <JCard dark>
              <a href={issue.bookletUrl} className="inline-flex w-full items-center justify-center gap-2 rounded-full bg-white px-4 py-2.5 text-sm font-semibold text-journal hover:bg-brand-50"><Download className="size-4" aria-hidden />Download full issue (PDF)</a>
              <p className="mt-3 text-xs text-stone-300">The complete issue as one booklet: cover, editorial board, contents and every article.</p>
            </JCard>
          )}
          <JCard>
            <h2 className="mb-2 font-semibold text-journal">Issue details</h2>
            <Deflist rows={[['Volume', issue.volume], ['Number', issue.number], ['Year', issue.year],
              issue.publishedAt && ['Published', formatDate(issue.publishedAt)], ['Articles', articles.length]]} />
          </JCard>
          <AppLink href="/jeltan/issues/" className="block text-center text-sm font-semibold text-journal-accent hover:underline">All issues</AppLink>
        </aside>
      </div>
    </JournalLayout>
  )
}
