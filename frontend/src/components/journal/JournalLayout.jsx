import { useEffect, useRef, useState } from 'react'
import { Head, router, usePage } from '@inertiajs/react'
import { ChevronDown, Download, ExternalLink, FileText, LockOpen, PenLine, Rss, Search } from 'lucide-react'
import { AppLink, isActive } from '../../lib/links'
import { Container, cx } from '../ui'

/* The JELTAN journal pages, laid out the way readers of scholarly journals
   expect: a journal masthead with the title band and a tab bar (Issues, More
   content, Submit, About), a contents-style article entry, and a journal
   footer — the pattern of the major journal platforms, in ELTAN's own identity. */

function menus(journal) {
  return [
    { label: 'Issues', href: '/jeltan/issues/', match: '/jeltan/issues/' },
    {
      label: 'More content', match: '/jeltan/search/', items: [
        ['/jeltan/#recent', 'Latest articles', 'The most recently published papers'],
        ['/jeltan/search/', 'Search the journal', 'By title, author, keyword or abstract'],
      ],
    },
    {
      label: 'Submit', match: ['/jeltan/author-guidelines/', '/jeltan/submit/', '/jeltan/my-submissions/'], items: [
        ['/jeltan/author-guidelines/', 'Author guidelines', 'Scope, sections, formatting and fees'],
        ['/jeltan/submit/', 'Submit a paper', journal.accepting ? 'Open for submissions' : 'Submissions are closed'],
        ...(journal.signedIn ? [['/jeltan/my-submissions/', 'My submissions', 'Track your papers through review']] : []),
      ],
    },
    {
      label: 'About', match: ['/jeltan/about/', '/jeltan/editorial-board/', '/jeltan/policies/'], items: [
        ['/jeltan/about/', 'About the journal', 'Aims, scope and publishing model'],
        ['/jeltan/editorial-board/', 'Editorial board', 'The editors and reviewers'],
        ['/jeltan/policies/', 'Policies', 'Peer review, ethics, open access, copyright'],
      ],
    },
  ]
}

function TabMenu({ menu, url }) {
  const [open, setOpen] = useState(false)
  const box = useRef(null)
  const matches = [].concat(menu.match || []).some((m) => isActive(url, m))
  useEffect(() => {
    if (!open) return undefined
    const close = (e) => { if (e.type === 'keydown' ? e.key === 'Escape' : !box.current?.contains(e.target)) setOpen(false) }
    document.addEventListener('pointerdown', close)
    document.addEventListener('keydown', close)
    return () => { document.removeEventListener('pointerdown', close); document.removeEventListener('keydown', close) }
  }, [open])
  useEffect(() => setOpen(false), [url])
  const tab = cx('flex items-center gap-1 border-b-[3px] px-3 py-3.5 text-[0.92rem] font-semibold whitespace-nowrap transition',
    matches ? 'border-journal-accent text-journal' : 'border-transparent text-stone-600 hover:text-journal')
  if (!menu.items) {
    return <AppLink href={menu.href} aria-current={matches ? 'page' : undefined} className={tab}>{menu.label}</AppLink>
  }
  return (
    <div ref={box} className="relative">
      <button type="button" aria-expanded={open} onClick={() => setOpen((o) => !o)} className={tab}>
        {menu.label}<ChevronDown className={cx('size-4 transition', open && 'rotate-180')} aria-hidden />
      </button>
      {open && (
        <div className="absolute top-full left-0 z-30 w-72 rounded-b-xl border-t-[3px] border-journal-accent bg-white p-2 shadow-lg ring-1 ring-line">
          {menu.items.map(([href, label, hint]) => (
            <AppLink key={href} href={href} className="block rounded-lg px-3 py-2.5 hover:bg-[#f4f1ec]">
              <span className="block text-sm font-semibold text-journal">{label}</span>
              {hint && <span className="block text-xs text-stone-500">{hint}</span>}
            </AppLink>
          ))}
        </div>
      )}
    </div>
  )
}

function Masthead({ journal }) {
  const { url } = usePage()
  const [query, setQuery] = useState('')
  const search = (e) => { e.preventDefault(); if (query.trim()) router.get('/jeltan/search/', { q: query.trim() }) }
  return (
    <header>
      {/* The title band */}
      <div className="bg-journal text-white">
        <Container className="flex flex-col gap-5 py-6 sm:py-8 md:flex-row md:items-center md:justify-between">
          <AppLink href="/jeltan/" className="group block">
            <span className="block font-paper text-4xl font-semibold tracking-tight sm:text-5xl">{journal.shortName || journal.name}</span>
            {journal.shortName && <span className="mt-1 block max-w-xl font-paper text-base text-white/80 italic sm:text-lg">{journal.name}</span>}
            <span className="mt-3 flex flex-wrap gap-x-4 gap-y-1 text-[0.72rem] tracking-wide text-white/60 uppercase">
              <span>{journal.publisher}</span>
              {journal.issnOnline && <span>Online ISSN {journal.issnOnline}</span>}
              {journal.issnPrint && <span>Print ISSN {journal.issnPrint}</span>}
            </span>
          </AppLink>
          <form role="search" onSubmit={search} className="flex w-full max-w-sm overflow-hidden rounded-lg bg-white ring-1 ring-white/20 md:w-80">
            <label htmlFor="jeltan-search" className="sr-only">Search {journal.shortName || 'the journal'}</label>
            <input id="jeltan-search" value={query} onChange={(e) => setQuery(e.target.value)} placeholder={`Search ${journal.shortName || 'the journal'}`}
              className="min-w-0 flex-1 border-0 px-4 py-2.5 text-sm text-ink focus:ring-0 focus:outline-none" />
            <button type="submit" className="grid w-11 place-items-center bg-journal-accent text-white hover:brightness-110" aria-label="Search"><Search className="size-4" aria-hidden /></button>
          </form>
        </Container>
      </div>
      {/* The tab bar */}
      <div className="border-b border-line bg-white">
        <Container className="flex items-center gap-1">
          <nav aria-label="Journal" className="flex items-center gap-1 overflow-x-auto [scrollbar-width:none] md:overflow-visible">
            <AppLink href="/jeltan/" aria-current={url === '/jeltan/' ? 'page' : undefined}
              className={cx('border-b-[3px] px-3 py-3.5 text-[0.92rem] font-semibold', url === '/jeltan/' ? 'border-journal-accent text-journal' : 'border-transparent text-stone-600 hover:text-journal')}>Home</AppLink>
            {menus(journal).map((menu) => <TabMenu key={menu.label} menu={menu} url={url} />)}
            {journal.isEditor && (
              <>
                <span aria-hidden className="mx-1 h-5 w-px bg-line" />
                <AppLink href="/jeltan/editor/" className={cx('border-b-[3px] px-3 py-3.5 text-[0.92rem] font-semibold whitespace-nowrap', url.startsWith('/jeltan/editor/') && !url.startsWith('/jeltan/editor/portal') ? 'border-journal-accent text-journal' : 'border-transparent text-stone-600 hover:text-journal')}>Editorial office</AppLink>
                <AppLink href="/jeltan/editor/portal/" className={cx('border-b-[3px] px-3 py-3.5 text-[0.92rem] font-semibold whitespace-nowrap', url.startsWith('/jeltan/editor/portal') ? 'border-journal-accent text-journal' : 'border-transparent text-stone-600 hover:text-journal')}>Portal</AppLink>
              </>
            )}
          </nav>
          <AppLink href="/jeltan/submit/" className="ml-auto hidden shrink-0 items-center gap-1.5 rounded-full bg-journal-accent px-4 py-2 text-sm font-semibold text-white transition hover:brightness-110 sm:inline-flex">
            <PenLine className="size-4" aria-hidden />Submit a paper
          </AppLink>
        </Container>
      </div>
    </header>
  )
}

function JournalFooter({ journal }) {
  const year = new Date().getFullYear()
  const cols = [
    ['About', [['/jeltan/about/', 'About the journal'], ['/jeltan/editorial-board/', 'Editorial board'], ['/jeltan/policies/', 'Policies']]],
    ['Authors', [['/jeltan/author-guidelines/', 'Author guidelines'], ['/jeltan/submit/', 'Submit a paper'], ['/jeltan/policies/', 'Open access']]],
    ['Read', [['/jeltan/issues/', 'All issues'], ['/jeltan/search/', 'Search'], ['/jeltan/feed/', 'Articles feed (RSS)'], ['/jeltan/issues/feed/', 'New issues feed (RSS)']]],
  ]
  return (
    <footer className="border-t border-line bg-[#f1ede6]">
      <Container className="grid gap-8 py-10 sm:grid-cols-2 lg:grid-cols-[1.4fr_1fr_1fr_1fr]">
        <div>
          <p className="font-paper text-2xl font-semibold text-journal">{journal.shortName || journal.name}</p>
          {journal.shortName && <p className="mt-1 font-paper text-stone-600 italic">{journal.name}</p>}
          <p className="mt-4 text-sm text-stone-600">Published by {journal.publisher}. Double-blind peer reviewed and free to read.</p>
          <p className="mt-3 space-y-0.5 text-xs text-stone-500">
            {journal.issnOnline && <span className="block">Online ISSN {journal.issnOnline}</span>}
            {journal.issnPrint && <span className="block">Print ISSN {journal.issnPrint}</span>}
            <span className="block">© {year} {journal.publisher}</span>
          </p>
        </div>
        {cols.map(([title, links]) => (
          <div key={title}>
            <p className="text-xs font-bold tracking-[0.14em] text-stone-500 uppercase">{title}</p>
            <ul className="mt-3 space-y-2 text-sm">
              {links.map(([href, label]) => <li key={label}><AppLink href={href} className="text-journal hover:text-journal-accent hover:underline">{label}</AppLink></li>)}
            </ul>
          </div>
        ))}
      </Container>
    </footer>
  )
}

/* The journal's masthead, tab bar and footer, inside the ELTAN site shell. */
export default function JournalLayout({ journal, children }) {
  return (
    <>
      <Head>
        <link rel="stylesheet" head-key="paper-font" href="https://fonts.googleapis.com/css2?family=Source+Serif+4:ital,opsz,wght@0,8..60,400;0,8..60,600;1,8..60,400&display=swap" />
      </Head>
      <Masthead journal={journal} />
      <div className="bg-[#fbfaf8]">
        <Container className="py-8 sm:py-12">{children}</Container>
      </div>
      <JournalFooter journal={journal} />
    </>
  )
}

/* ---- shared pieces ------------------------------------------------------ */

export function JCard({ className, children, quiet, dark }) {
  const tone = dark ? 'bg-journal text-white ring-journal' : quiet ? 'bg-[#f7f5f2] ring-transparent' : 'bg-white ring-line'
  return <div className={cx('rounded-xl p-6 ring-1', tone, className)}>{children}</div>
}

export function JTitle({ children, className }) {
  return <h1 className={cx('font-paper text-3xl font-semibold tracking-tight text-journal sm:text-4xl', className)}>{children}</h1>
}

export function JH2({ children, id, className }) {
  return <h2 id={id} className={cx('mb-4 text-xs font-bold tracking-[0.14em] text-stone-500 uppercase', className)}>{children}</h2>
}

/* A contents heading: the section name over a rule, as journals set them. */
export function SectionHeading({ id, children }) {
  return (
    <h2 id={id} className="scroll-mt-24 border-b-2 border-journal pb-2 font-paper text-2xl font-semibold text-journal">{children}</h2>
  )
}

/* One article as a table-of-contents entry: title, authors, the citation line, then its actions. */
export function Entry({ article, showIssue = true }) {
  const { journal } = usePage().props
  const [open, setOpen] = useState(false)
  const abstract = article.abstractFull
  return (
    <article className="border-b border-line py-5 last:border-b-0">
      {article.section && !article.hideSection && <p className="mb-1 text-[0.7rem] font-bold tracking-[0.14em] text-journal-accent uppercase">{article.section}</p>}
      <h3 className="font-paper text-[1.2rem] leading-snug font-semibold">
        <AppLink href={article.url} className="text-journal hover:text-journal-accent hover:underline">{article.title}</AppLink>
      </h3>
      {article.authors && <p className="mt-1 text-sm text-stone-700">{article.authors}</p>}
      <p className="mt-1.5 text-[0.8rem] leading-relaxed text-stone-500">
        <i>{journal?.shortName || journal?.name}</i>
        {showIssue && article.citation && <>, {article.citation}</>}
        {article.pages && <>, Pages {article.pages}</>}
        {article.doi && <>, <a href={`https://doi.org/${article.doi}`} className="text-journal-accent hover:underline">https://doi.org/{article.doi}</a></>}
      </p>
      {!abstract && article.abstract && <p className="mt-2 font-paper text-[0.98rem] leading-relaxed text-stone-600">{article.abstract}</p>}
      <div className="mt-2.5 flex flex-wrap items-center gap-x-4 gap-y-2 text-sm">
        {abstract && (
          <button type="button" onClick={() => setOpen((o) => !o)} aria-expanded={open}
            className="inline-flex items-center gap-1 font-semibold text-journal-accent hover:underline">
            Abstract<ChevronDown className={cx('size-4 transition', open && 'rotate-180')} aria-hidden />
          </button>
        )}
        <AppLink href={article.url} className="inline-flex items-center gap-1 font-semibold text-journal-accent hover:underline"><FileText className="size-3.5" aria-hidden />View article</AppLink>
        {article.pdfUrl && <a href={article.pdfUrl} className="inline-flex items-center gap-1 font-semibold text-journal-accent hover:underline"><Download className="size-3.5" aria-hidden />PDF</a>}
        <span className="inline-flex items-center gap-1 text-xs font-semibold text-emerald-700" title="Free to read and download"><LockOpen className="size-3.5" aria-hidden />Open access</span>
      </div>
      {abstract && open && <p className="mt-3 border-l-[3px] border-journal-accent/60 pl-4 font-paper text-[0.98rem] leading-relaxed text-stone-700">{abstract}</p>}
    </article>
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

/* ---- the issue pages' right-hand column ------------------------------------ */

export function IssueSidebar({ sidebar, children }) {
  const [tab, setTab] = useState('latest')
  const [year, setYear] = useState(sidebar.years.find((y) => y.issues.some((i) => i.current))?.year || sidebar.years[0]?.year)
  const issues = sidebar.years.find((y) => y.year === Number(year))?.issues || []
  const list = tab === 'latest' ? sidebar.latest : sidebar.mostRead
  return (
    <aside className="space-y-5">
      {children}
      {sidebar.years.length > 0 && (
        <JCard className="p-5">
          <h2 className="font-paper text-lg font-semibold text-journal">Browse issues</h2>
          <label htmlFor="issue-year" className="mt-3 block text-xs font-semibold text-stone-500">Year</label>
          <select id="issue-year" value={year} onChange={(e) => setYear(e.target.value)} className="mt-1 w-full rounded-lg border-0 py-2 pl-3 text-sm ring-1 ring-stone-300 focus:ring-2 focus:ring-journal-accent">
            {sidebar.years.map((y) => <option key={y.year} value={y.year}>{y.year}</option>)}
          </select>
          <ul className="mt-3 space-y-1 text-sm">
            {issues.map((i) => (
              <li key={i.url}>
                <AppLink href={i.url} aria-current={i.current ? 'page' : undefined}
                  className={cx('block rounded-lg px-2.5 py-1.5', i.current ? 'bg-journal text-white' : 'text-journal hover:bg-[#f4f1ec]')}>{i.label}</AppLink>
              </li>
            ))}
          </ul>
          <AppLink href="/jeltan/issues/" className="mt-3 inline-block text-sm font-semibold text-journal-accent hover:underline">All issues</AppLink>
        </JCard>
      )}
      {(sidebar.latest.length > 0) && (
        <JCard className="p-0">
          <div role="tablist" aria-label="Articles" className="flex border-b border-line">
            {[['latest', 'Latest'], ['mostRead', 'Most read']].map(([key, label]) => (
              <button key={key} type="button" role="tab" aria-selected={tab === key} onClick={() => setTab(key)}
                className={cx('flex-1 border-b-[3px] py-3 text-sm font-semibold', tab === key ? 'border-journal-accent text-journal' : 'border-transparent text-stone-500 hover:text-journal')}>{label}</button>
            ))}
          </div>
          <ol role="tabpanel" className="divide-y divide-line px-5">
            {list.map((a) => (
              <li key={a.url} className="py-3">
                <AppLink href={a.url} className="font-paper leading-snug font-semibold text-journal hover:text-journal-accent hover:underline">{a.title}</AppLink>
                {a.authors && <p className="mt-0.5 text-xs text-stone-500">{a.authors}</p>}
              </li>
            ))}
          </ol>
        </JCard>
      )}
      <JCard dark className="p-5">
        <h2 className="font-paper text-lg font-semibold">Publish with us</h2>
        <p className="mt-1.5 text-sm text-white/75">Research and practice in English language teaching, double-blind peer reviewed and free to read.</p>
        <AppLink href="/jeltan/author-guidelines/" className="mt-4 inline-flex items-center gap-1.5 rounded-full bg-white px-4 py-2 text-sm font-semibold text-journal hover:bg-brand-50">Author guidelines</AppLink>
      </JCard>
      <JCard className="p-5">
        <h2 className="flex items-center gap-2 font-paper text-lg font-semibold text-journal"><Rss className="size-4 text-journal-accent" aria-hidden />Feeds</h2>
        <ul className="mt-2 space-y-1.5 text-sm">
          <li><a href={sidebar.feeds.articles} className="inline-flex items-center gap-1 text-journal-accent hover:underline">Latest articles <ExternalLink className="size-3" aria-hidden /></a></li>
          <li><a href={sidebar.feeds.issues} className="inline-flex items-center gap-1 text-journal-accent hover:underline">New issues <ExternalLink className="size-3" aria-hidden /></a></li>
        </ul>
      </JCard>
    </aside>
  )
}

