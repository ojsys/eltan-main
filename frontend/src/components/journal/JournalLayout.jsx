import { Head, usePage } from '@inertiajs/react'
import { PenLine } from 'lucide-react'
import { AppLink, isActive } from '../../lib/links'
import { Container, cx } from '../ui'

const NAV = [
  ['/jeltan/', 'Home', true],
  ['/jeltan/about/', 'About'],
  ['/jeltan/issues/', 'Issues'],
  ['/jeltan/editorial-board/', 'Editorial board'],
  ['/jeltan/author-guidelines/', 'For authors'],
  ['/jeltan/policies/', 'Policies'],
  ['/jeltan/search/', 'Search'],
]

/* The journal's own masthead and navigation, inside the ELTAN site shell. */
export default function JournalLayout({ journal, children, wide = false }) {
  const { url } = usePage()
  const nav = [
    ...NAV,
    ...(journal.signedIn ? [['/jeltan/my-submissions/', 'My submissions']] : []),
    ...(journal.isEditor ? [['/jeltan/editor/', 'Editorial office'], ['/jeltan/editor/portal/', 'Portal']] : []),
  ]
  return (
    <>
      <Head>
        <link rel="stylesheet" head-key="paper-font" href="https://fonts.googleapis.com/css2?family=Source+Serif+4:ital,opsz,wght@0,8..60,400;0,8..60,600;1,8..60,400&display=swap" />
      </Head>
      <header className="border-b border-line bg-white">
        <Container className="pt-10 pb-0 sm:pt-12">
          <div className="flex flex-col gap-6 sm:flex-row sm:items-end sm:justify-between">
            <div>
              <AppLink href="/jeltan/" className="font-paper text-3xl font-semibold tracking-tight text-journal sm:text-4xl">{journal.name}</AppLink>
              <div aria-hidden className="mt-3 h-[3px] w-12 rounded-full bg-journal-accent" />
              {journal.tagline && <p className="mt-3 max-w-2xl font-paper text-lg text-stone-600 italic">{journal.tagline}</p>}
              <p className="mt-3 flex flex-wrap gap-x-4 gap-y-1 text-xs text-stone-500">
                <span>Published by {journal.publisher}</span>
                {journal.issnOnline && <span>ISSN {journal.issnOnline} (online)</span>}
                {journal.issnPrint && <span>ISSN {journal.issnPrint} (print)</span>}
                <span>Double-blind peer reviewed</span>
              </p>
            </div>
            {journal.currentIssue && (
              <div className="shrink-0 rounded-2xl bg-[#f7f5f2] px-5 py-3 text-right ring-1 ring-line">
                <p className="text-[0.68rem] font-bold tracking-wider text-stone-500 uppercase">Current issue</p>
                <p className="font-paper text-lg font-semibold text-journal">{journal.currentIssue}</p>
              </div>
            )}
          </div>
          <nav aria-label="Journal" className="mt-8 -mb-px flex items-center gap-1 overflow-x-auto overflow-y-hidden [scrollbar-width:none]">
            {nav.map(([href, label, exact]) => {
              const on = isActive(url, href, { exact }) && !(href === '/jeltan/editor/' && url.startsWith('/jeltan/editor/portal'))
              return (
                <AppLink key={href} href={href} aria-current={on ? 'page' : undefined}
                  className={cx('border-b-2 px-3 py-3 text-sm font-semibold whitespace-nowrap transition',
                    on ? 'border-journal-accent text-journal' : 'border-transparent text-stone-500 hover:text-journal')}>
                  {label}
                </AppLink>
              )
            })}
            <AppLink href="/jeltan/submit/" className="ml-auto inline-flex shrink-0 items-center gap-1.5 rounded-full bg-journal px-4 py-2 text-sm font-semibold text-white transition hover:bg-[#1c3447]">
              <PenLine className="size-4" aria-hidden />Submit a paper
            </AppLink>
          </nav>
        </Container>
      </header>
      <div className="bg-[#fbfaf8]">
        <Container size={wide ? 'xl' : 'xl'} className="py-10 sm:py-14">{children}</Container>
      </div>
    </>
  )
}

/* Small shared pieces for the journal pages. */
export function JCard({ className, children, quiet, dark }) {
  const tone = dark ? 'bg-journal text-white ring-journal' : quiet ? 'bg-[#f7f5f2] ring-transparent' : 'bg-white ring-line'
  return <div className={cx('rounded-2xl p-6 ring-1', tone, className)}>{children}</div>
}

export function JTitle({ children, className }) {
  return <h1 className={cx('font-paper text-3xl font-semibold tracking-tight text-journal sm:text-4xl', className)}>{children}</h1>
}

export function JH2({ children, id, className }) {
  return <h2 id={id} className={cx('mb-4 text-xs font-bold tracking-[0.14em] text-stone-500 uppercase', className)}>{children}</h2>
}

export function Entry({ article, showIssue }) {
  return (
    <div className="border-t border-line py-5 first:border-t-0 first:pt-0">
      {article.section && <p className="mb-1 text-[0.7rem] font-bold tracking-[0.14em] text-journal-accent uppercase">{article.section}</p>}
      <AppLink href={article.url} className="font-paper text-xl leading-snug font-semibold text-journal hover:text-journal-accent">{article.title}</AppLink>
      {article.authors && <p className="mt-1 text-sm text-stone-600">{article.authors}</p>}
      {article.abstract && <p className="mt-2 font-paper text-[0.98rem] leading-relaxed text-stone-600">{article.abstract}</p>}
      <p className="mt-2 flex flex-wrap gap-x-4 gap-y-1 text-xs text-stone-500">
        {showIssue && article.issue && <span>{article.issue}</span>}
        {article.pages && <span>pp. {article.pages}</span>}
        {article.doi && <span>DOI {article.doi}</span>}
        {article.pdfUrl && <a href={article.pdfUrl} className="font-semibold text-journal-accent hover:underline">PDF</a>}
      </p>
    </div>
  )
}

export function Deflist({ rows }) {
  return (
    <dl className="divide-y divide-line text-sm">
      {rows.filter(Boolean).map(([k, v]) => (
        <div key={k} className="flex justify-between gap-4 py-2.5"><dt className="text-stone-500">{k}</dt><dd className="text-right font-medium text-journal">{v}</dd></div>
      ))}
    </dl>
  )
}
