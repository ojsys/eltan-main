import { Head } from '@inertiajs/react'
import { AppLink } from '../../lib/links'
import { formatDate } from '../../lib/format'
import JournalLayout, { JCard, JTitle } from '../../components/journal/JournalLayout'

export function IssueCover({ issue, className = '' }) {
  return (
    <div className={`relative overflow-hidden rounded-xl bg-gradient-to-br from-journal to-[#2c4a63] ${className}`}>
      {issue.cover ? <img src={issue.cover} alt="" className="size-full object-cover" /> : (
        <div className="flex size-full flex-col justify-between p-5 text-white">
          <span aria-hidden className="h-[3px] w-10 rounded-full bg-brand-400" />
          <div><p className="font-paper text-2xl leading-tight font-semibold">Vol. {issue.volume}<br />No. {issue.number}</p><p className="mt-2 text-sm text-stone-300">{issue.year}</p></div>
        </div>
      )}
    </div>
  )
}

export default function Issues({ journal, issues }) {
  return (
    <JournalLayout journal={journal}>
      <Head title={`Issue archive — ${journal.name}`} />
      <JTitle>Issue archive</JTitle>
      <p className="mt-3 max-w-xl text-stone-600">Every issue of {journal.name}, most recent first. All articles are free to read and download.</p>
      <div className="mt-8 grid grid-cols-2 gap-5 md:grid-cols-3 lg:grid-cols-4">
        {issues.length ? issues.map((issue) => (
          <AppLink key={issue.url} href={issue.url} className="group block">
            <IssueCover issue={issue} className="aspect-[3/4] shadow-[var(--shadow-card)] transition group-hover:-translate-y-1 group-hover:shadow-[var(--shadow-lift)]" />
            <p className="mt-3 font-semibold text-journal group-hover:text-journal-accent">{issue.label}</p>
            {issue.title && <p className="text-sm text-stone-600">{issue.title}</p>}
            <p className="mt-0.5 text-xs text-stone-500">{issue.articleCount} article{issue.articleCount === 1 ? '' : 's'}{issue.publishedAt ? ` · ${formatDate(issue.publishedAt, { month: 'long', year: 'numeric' })}` : ''}</p>
          </AppLink>
        )) : <JCard className="col-span-full py-12 text-center text-stone-500">No issues have been published yet.</JCard>}
      </div>
    </JournalLayout>
  )
}
