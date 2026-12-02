import { Head } from '@inertiajs/react'
import { ArrowRight } from 'lucide-react'
import { AppLink } from '../../lib/links'
import { formatDate } from '../../lib/format'
import { Html } from '../../components/ui'
import JournalLayout, { Entry, JCard, JH2 } from '../../components/journal/JournalLayout'

const plural = (n, word) => `${n} ${word}${n === 1 ? '' : 's'}`

export default function Home({ journal, settings, currentIssue, recent, sections, boardCount }) {
  return (
    <JournalLayout journal={journal}>
      <Head title={journal.name} />
      <div className="grid grid-cols-[minmax(0,1fr)] gap-10 lg:grid-cols-[minmax(0,1fr)_20rem]">
        <div className="min-w-0 space-y-12">
          {currentIssue && (
            <section aria-labelledby="current-issue">
              <div className="flex items-baseline justify-between gap-4">
                <JH2 id="current-issue">Current issue</JH2>
                <span className="font-paper text-lg text-journal">{currentIssue.label}</span>
              </div>
              {currentIssue.title && <p className="-mt-2 mb-4 font-paper text-lg text-stone-600 italic">{currentIssue.title}</p>}
              <JCard>
                {currentIssue.articles.length ? currentIssue.articles.map((a) => <Entry key={a.url} article={a} />)
                  : <p className="text-stone-500">No articles have been added to this issue yet.</p>}
                <AppLink href={currentIssue.url} className="mt-4 inline-flex items-center gap-1.5 text-sm font-semibold text-journal-accent hover:underline">View the full issue <ArrowRight className="size-4" aria-hidden /></AppLink>
              </JCard>
            </section>
          )}
          {recent.length > 0 && (
            <section aria-labelledby="recent">
              <JH2 id="recent">Recently published</JH2>
              <JCard>
                {recent.map((a) => (
                  <Entry key={a.url} article={{ ...a, pages: '', doi: '', section: '', pdfUrl: null, issue: [a.issue, a.publishedAt && formatDate(a.publishedAt)].filter(Boolean).join(' · ') }} showIssue />
                ))}
              </JCard>
            </section>
          )}
          {!currentIssue && !recent.length && (
            <JCard className="py-12 text-center">
              <h2 className="font-paper text-2xl font-semibold text-journal">The first issue is on its way</h2>
              <p className="mx-auto mt-2 max-w-md text-stone-600">{journal.shortName} is open for submissions. Papers accepted now will appear in the inaugural issue.</p>
              <AppLink href="/jeltan/submit/" className="mt-6 inline-flex rounded-full bg-journal px-5 py-2.5 text-sm font-semibold text-white hover:bg-[#1c3447]">Submit a paper</AppLink>
            </JCard>
          )}
          {settings.aimsAndScope && (
            <section aria-labelledby="scope">
              <JH2 id="scope">About the journal</JH2>
              <Html bare html={settings.aimsAndScope} className="paper-prose line-clamp-[10]" />
              <AppLink href="/jeltan/about/" className="mt-2 inline-flex items-center gap-1.5 text-sm font-semibold text-journal-accent hover:underline">Read more <ArrowRight className="size-4" aria-hidden /></AppLink>
            </section>
          )}
        </div>

        <aside className="space-y-5">
          <JCard dark>
            <h2 className="font-paper text-xl font-semibold">Submit your research</h2>
            {journal.accepting ? (
              <>
                <p className="mt-2 text-sm text-stone-300">Open to ELTAN members and the wider public. Nothing is charged to submit.</p>
                <AppLink href="/jeltan/submit/" className="mt-4 inline-flex w-full justify-center rounded-full bg-white px-4 py-2.5 text-sm font-semibold text-journal hover:bg-brand-50">Start a submission</AppLink>
                <AppLink href="/jeltan/author-guidelines/" className="mt-3 block text-center text-sm text-stone-300 underline-offset-2 hover:underline">Read the author guidelines →</AppLink>
              </>
            ) : <p className="mt-2 text-sm text-stone-300">{journal.closedMessage}</p>}
          </JCard>
          <JCard>
            <h2 className="font-semibold text-journal">Peer review</h2>
            <p className="mt-2 text-sm text-stone-600">Every research paper is read by at least {plural(settings.reviewsRequired, 'independent reviewer')} under double-blind review — authors and reviewers are not identified to each other.</p>
            <AppLink href="/jeltan/policies/" className="mt-3 inline-block text-sm font-semibold text-journal-accent hover:underline">Our policies →</AppLink>
          </JCard>
          {sections.length > 0 && (
            <JCard>
              <h2 className="font-semibold text-journal">Sections</h2>
              <ul className="mt-3 divide-y divide-line text-sm">
                {sections.map((s) => (
                  <li key={s.name} className="flex items-center justify-between gap-3 py-2">
                    <span>{s.name}</span>
                    <span className={s.peerReviewed ? 'rounded-full bg-emerald-50 px-2 py-0.5 text-xs font-semibold text-emerald-800' : 'rounded-full bg-sky-50 px-2 py-0.5 text-xs font-semibold text-sky-800'}>{s.peerReviewed ? 'Peer reviewed' : 'Editor reviewed'}</span>
                  </li>
                ))}
              </ul>
            </JCard>
          )}
          {boardCount > 0 && (
            <JCard quiet>
              <h2 className="font-semibold text-journal">Editorial board</h2>
              <p className="mt-2 text-sm text-stone-600">{plural(boardCount, 'editor')} and board member{boardCount === 1 ? '' : 's'} oversee the journal.</p>
              <AppLink href="/jeltan/editorial-board/" className="mt-3 inline-block text-sm font-semibold text-journal-accent hover:underline">Meet the board →</AppLink>
            </JCard>
          )}
        </aside>
      </div>
    </JournalLayout>
  )
}

