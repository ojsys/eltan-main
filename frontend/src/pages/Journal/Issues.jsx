import { Head } from '@inertiajs/react'
import { AppLink } from '../../lib/links'
import JournalLayout, { IssueSidebar, JCard, JTitle, SectionHeading } from '../../components/journal/JournalLayout'

export function IssueCover({ issue, className = '' }) {
  return (
    <div className={`relative overflow-hidden rounded-md bg-gradient-to-br from-journal to-[#2c4a63] ${className}`}>
      {issue.cover ? <img src={issue.cover} alt="" className="size-full object-cover" /> : (
        <div className="flex size-full flex-col justify-between p-[12%] text-white">
          <span aria-hidden className="h-[3px] w-1/4 rounded-full bg-brand-400" />
          <div><p className="font-paper text-[clamp(0.9rem,2.2vw,1.5rem)] leading-tight font-semibold">Vol. {issue.volume}<br />No. {issue.number}</p><p className="mt-1 text-xs text-stone-300">{issue.year}</p></div>
        </div>
      )}
    </div>
  )
}

/* The archive, browsed by year as journal platforms do: each year's issues with cover and citation. */
export default function Issues({ journal, issues, sidebar }) {
  const years = []
  issues.forEach((issue) => {
    const group = years.find((y) => y.year === issue.year)
    if (group) group.issues.push(issue)
    else years.push({ year: issue.year, issues: [issue] })
  })
  return (
    <JournalLayout journal={journal}>
      <Head title={`All issues — ${journal.name}`} />
      <div className="grid grid-cols-[minmax(0,1fr)] gap-10 lg:grid-cols-[minmax(0,1fr)_20rem]">
        <div className="min-w-0">
          <JTitle>All issues</JTitle>
          <p className="mt-2 max-w-xl text-stone-600">Every issue of {journal.name}, most recent first. All articles are free to read and download.</p>
          {years.length > 1 && (
            <nav aria-label="Years" className="mt-6 flex flex-wrap gap-2">
              {years.map((y) => <a key={y.year} href={`#year-${y.year}`} className="rounded-full px-3.5 py-1.5 text-sm font-semibold text-journal ring-1 ring-line hover:bg-white">{y.year}</a>)}
            </nav>
          )}
          <div className="mt-8 space-y-10">
            {years.length ? years.map((y) => (
              <section key={y.year} aria-labelledby={`year-${y.year}`}>
                <SectionHeading id={`year-${y.year}`}>{y.year}</SectionHeading>
                <ul className="divide-y divide-line">
                  {y.issues.map((issue) => (
                    <li key={issue.url}>
                      <AppLink href={issue.url} className="group flex items-center gap-5 py-5">
                        <IssueCover issue={issue} className="aspect-[3/4] w-20 shrink-0 shadow-[var(--shadow-card)] ring-1 ring-line transition group-hover:-translate-y-0.5" />
                        <div className="min-w-0">
                          <p className="font-paper text-xl font-semibold text-journal group-hover:text-journal-accent group-hover:underline">Volume {issue.volume}, Issue {issue.number}</p>
                          <p className="text-sm text-stone-600">{issue.date}</p>
                          {issue.title && <p className="mt-1 font-paper text-stone-700 italic">{issue.title}</p>}
                          <p className="mt-1 text-xs text-stone-500">{issue.articleCount} article{issue.articleCount === 1 ? '' : 's'}</p>
                        </div>
                      </AppLink>
                    </li>
                  ))}
                </ul>
              </section>
            )) : <JCard className="py-12 text-center text-stone-500">No issues have been published yet.</JCard>}
          </div>
        </div>
        <div className="lg:sticky lg:top-24 lg:self-start"><IssueSidebar sidebar={sidebar} /></div>
      </div>
    </JournalLayout>
  )
}
