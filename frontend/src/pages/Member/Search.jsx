import { useState } from 'react'
import { Head, router } from '@inertiajs/react'
import { BadgeCheck, CircleSlash, Search as SearchIcon, UserPlus } from 'lucide-react'
import { Badge, Button, ButtonLink, Card, Container, EmptyState, PageHero } from '../../components/ui'

/* Public: check whether someone is an ELTAN member. Never shows email addresses. */
export default function Search({ query, results, tooShort, nameSearchLocked, joinUrl, subscribeUrl }) {
  const [q, setQ] = useState(query)
  return (
    <>
      <Head title="Verify a member" />
      <PageHero eyebrow="Membership" title="Verify a member" intro="Check whether someone is an ELTAN member, by ELTAN number, full email address, or name.">
        <form role="search" className="mt-8 flex max-w-xl gap-2" onSubmit={(e) => { e.preventDefault(); if (q.trim()) router.get('/accounts/member_search/', { query: q.trim() }) }}>
          <label htmlFor="member-q" className="sr-only">ELTAN number, email or name</label>
          <input id="member-q" value={q} onChange={(e) => setQ(e.target.value)} placeholder="e.g. 1042, a.obi@example.com or Ada Obi"
            className="min-w-0 flex-1 rounded-full border-0 bg-white px-5 py-3 ring-1 ring-stone-300 focus:ring-2 focus:ring-brand-500 focus:outline-none" />
          <Button type="submit"><SearchIcon className="size-4" aria-hidden />Search</Button>
        </form>
      </PageHero>
      <Container size="md" className="py-10">
        {query && (nameSearchLocked ? (
          <p className="text-stone-600">Searching by name is for ELTAN members. Anyone can check a person by their ELTAN number or full email address. <a href={subscribeUrl} className="font-semibold text-brand-700 hover:underline">Become a member</a></p>
        ) : tooShort ? <p className="text-stone-600">Type at least three letters of a name, an ELTAN number, or a full email address.</p>
          : results.length ? (
            <>
              <p className="mb-3 text-sm text-stone-500">{results.length === 20 ? 'The first 20 matches' : `${results.length} match${results.length === 1 ? '' : 'es'}`} for “{query}”</p>
              <Card className="divide-y divide-line">
                {results.map((r, i) => (
                  <div key={`${r.eltanNumber}-${i}`} className="flex items-center justify-between gap-4 px-5 py-4">
                    <div><p className="font-semibold">{r.name}</p>{r.eltanNumber && <p className="font-mono text-xs text-stone-500">ELTAN No. {r.eltanNumber}</p>}</div>
                    {r.active ? <Badge tone="live"><BadgeCheck className="size-3" aria-hidden />Current member</Badge> : <Badge tone="neutral"><CircleSlash className="size-3" aria-hidden />Membership not current</Badge>}
                  </div>
                ))}
              </Card>
            </>
          ) : <EmptyState icon={SearchIcon} title="No member found" action={<ButtonLink href={joinUrl} size="sm"><UserPlus className="size-4" aria-hidden />Join ELTAN</ButtonLink>}>Nobody matches “{query}”. Check the spelling, or try the ELTAN number.</EmptyState>)}
      </Container>
    </>
  )
}
