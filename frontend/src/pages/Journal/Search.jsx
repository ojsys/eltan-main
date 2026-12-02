import { useState } from 'react'
import { Head, router } from '@inertiajs/react'
import { Search as SearchIcon } from 'lucide-react'
import { Button } from '../../components/ui'
import JournalLayout, { Entry, JCard, JTitle } from '../../components/journal/JournalLayout'

export default function Search({ journal, query, count, results, pagination }) {
  const [q, setQ] = useState(query)
  const go = (page) => router.get('/jeltan/search/', { q, ...(page > 1 ? { page } : {}) }, { preserveState: true })
  return (
    <JournalLayout journal={journal}>
      <Head title={`Search — ${journal.name}`} />
      <JTitle>Search {journal.shortName}</JTitle>
      <p className="mt-3 max-w-xl text-stone-600">Search the full archive by title, abstract, keyword or author.</p>
      <form role="search" className="mt-6 mb-8 flex max-w-2xl gap-2" onSubmit={(e) => { e.preventDefault(); go(1) }}>
        <label htmlFor="q" className="sr-only">Search articles</label>
        <input id="q" type="search" value={q} onChange={(e) => setQ(e.target.value)} placeholder="e.g. reading comprehension, or Obi"
          className="min-w-0 flex-1 rounded-full border-0 px-5 py-3 ring-1 ring-stone-300 focus:ring-2 focus:ring-journal focus:outline-none" />
        <Button type="submit" className="bg-journal shadow-none hover:bg-[#1c3447]"><SearchIcon className="size-4" aria-hidden />Search</Button>
      </form>
      {query && <p className="mb-4 text-xs font-bold tracking-[0.14em] text-stone-500 uppercase">{count} result{count === 1 ? '' : 's'} for “{query}”</p>}
      {results.length > 0 ? (
        <JCard>{results.map((a) => <Entry key={a.url} article={a} showIssue />)}</JCard>
      ) : query ? <JCard className="py-12 text-center text-stone-500">Nothing matched that search. Try a broader term, or an author’s surname.</JCard> : null}
      {pagination.pages > 1 && (
        <nav aria-label="Search results pages" className="mt-8 flex items-center justify-center gap-3 text-sm">
          {pagination.page > 1 && <Button variant="secondary" size="sm" onClick={() => go(pagination.page - 1)}>← Previous</Button>}
          <span className="text-stone-500">Page {pagination.page} of {pagination.pages}</span>
          {pagination.page < pagination.pages && <Button variant="secondary" size="sm" onClick={() => go(pagination.page + 1)}>Next →</Button>}
        </nav>
      )}
    </JournalLayout>
  )
}
