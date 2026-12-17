import { Head } from '@inertiajs/react'
import { ChevronLeft, ChevronRight, Download, ListTree } from 'lucide-react'
import { AppLink } from '../../lib/links'
import { Html } from '../../components/ui'
import JournalLayout, { Entry, IssueSidebar, JCard, SectionHeading } from '../../components/journal/JournalLayout'
import { IssueCover } from './Issues'

function IssueNavigation({ sections, className }) {
  if (sections.length < 2) return null
  return (
    <JCard className={className}>
      <h2 className="flex items-center gap-2 font-paper text-lg font-semibold text-journal"><ListTree className="size-4 text-journal-accent" aria-hidden />Issue navigation</h2>
      <ul className="mt-2 space-y-1 text-sm">
        {sections.map((s) => (
          <li key={s.id}><a href={`#${s.id}`} className="flex justify-between gap-3 rounded-lg px-2 py-1.5 text-journal hover:bg-[#f4f1ec]">
            <span>{s.name}</span>{s.articles.length > 0 && <span className="text-stone-400">{s.articles.length}</span>}
          </a></li>
        ))}
      </ul>
    </JCard>
  )
}

/* One issue, laid out as a journal contents page: the issue header, then the
   contents grouped by section, with the issue picker and reading lists beside. */
export default function Issue({ journal, issue, sections, articleCount, previous, next, sidebar }) {
  return (
    <JournalLayout journal={journal}>
      <Head title={`${issue.citation} — ${journal.name}`} />

      {/* The issue header */}
      <section className="grid grid-cols-[7.5rem_minmax(0,1fr)] gap-5 border-b border-line pb-8 sm:grid-cols-[10rem_minmax(0,1fr)] sm:gap-8">
        <IssueCover issue={issue} className="aspect-[3/4] shadow-[var(--shadow-lift)] ring-1 ring-line" />
        <div className="min-w-0">
          <p className="text-xs font-bold tracking-[0.14em] text-journal-accent uppercase">Issue</p>
          <h1 className="mt-1.5 font-paper text-3xl font-semibold tracking-tight text-journal sm:text-4xl">Volume {issue.volume}, Issue {issue.number}</h1>
          <p className="mt-1 font-paper text-lg text-stone-600">{issue.date}</p>
          {issue.title && <p className="mt-2 font-paper text-lg text-stone-700 italic">{issue.title}</p>}
          <p className="mt-3 flex flex-wrap gap-x-4 gap-y-1 text-xs text-stone-500">
            {journal.issnOnline && <span>Online ISSN {journal.issnOnline}</span>}
            {journal.issnPrint && <span>Print ISSN {journal.issnPrint}</span>}
            <span>{articleCount} article{articleCount === 1 ? '' : 's'}</span>
          </p>
          <div className="mt-5 flex flex-wrap items-center gap-3">
            {issue.bookletUrl && (
              <a href={issue.bookletUrl} className="inline-flex items-center gap-2 rounded-full bg-journal px-4 py-2 text-sm font-semibold text-white hover:bg-[#1c3447]"><Download className="size-4" aria-hidden />Full issue (PDF)</a>
            )}
            <nav aria-label="Other issues" className="flex items-center gap-1 text-sm font-semibold">
              {previous ? <AppLink href={previous.url} title={previous.label} className="inline-flex items-center gap-0.5 rounded-full px-3 py-2 text-journal ring-1 ring-line hover:bg-white"><ChevronLeft className="size-4" aria-hidden />Previous</AppLink>
                : <span className="inline-flex items-center gap-0.5 rounded-full px-3 py-2 text-stone-300 ring-1 ring-line"><ChevronLeft className="size-4" aria-hidden />Previous</span>}
              {next ? <AppLink href={next.url} title={next.label} className="inline-flex items-center gap-0.5 rounded-full px-3 py-2 text-journal ring-1 ring-line hover:bg-white">Next<ChevronRight className="size-4" aria-hidden /></AppLink>
                : <span className="inline-flex items-center gap-0.5 rounded-full px-3 py-2 text-stone-300 ring-1 ring-line">Next<ChevronRight className="size-4" aria-hidden /></span>}
            </nav>
          </div>
        </div>
      </section>
      {issue.description && <Html bare html={issue.description} className="paper-prose mt-6 max-w-3xl" />}

      <div className="mt-8 grid grid-cols-[minmax(0,1fr)] gap-10 lg:grid-cols-[minmax(0,1fr)_20rem]">
        <div className="min-w-0 space-y-10">
          <IssueNavigation sections={sections} className="lg:hidden" />
          {sections.length ? sections.map((s) => (
            <section key={s.id} aria-labelledby={s.id}>
              <SectionHeading id={s.id}>{s.name}</SectionHeading>
              {s.editorial ? <Html bare html={s.editorial} className="paper-prose mt-4" /> : (
                <div>{s.articles.map((a) => <Entry key={a.url} article={{ ...a, hideSection: true }} />)}</div>
              )}
            </section>
          )) : <JCard className="text-stone-500">This issue has no published articles yet.</JCard>}
          <p className="border-t border-line pt-5 text-sm">
            <AppLink href="/jeltan/issues/" className="font-semibold text-journal-accent hover:underline">All issues</AppLink>
          </p>
        </div>
        <div className="lg:sticky lg:top-24 lg:self-start">
          <IssueSidebar sidebar={sidebar}>
            <IssueNavigation sections={sections} className="hidden p-5 lg:block" />
          </IssueSidebar>
        </div>
      </div>
    </JournalLayout>
  )
}
