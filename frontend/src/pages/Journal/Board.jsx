import { Head } from '@inertiajs/react'
import JournalLayout, { JCard, JTitle } from '../../components/journal/JournalLayout'

export default function Board({ journal, board }) {
  return (
    <JournalLayout journal={journal}>
      <Head title={`Editorial board — ${journal.name}`} />
      <JTitle>Editorial board</JTitle>
      <p className="mt-3 max-w-xl text-stone-600">The editors and board members responsible for {journal.name}.</p>
      <div className="mt-8 grid gap-4 md:grid-cols-2">
        {board.length ? board.map((m) => (
          <JCard key={`${m.name}-${m.position}`} className="flex gap-5">
            {m.photo ? <img src={m.photo} alt="" className="size-20 shrink-0 rounded-full object-cover" />
              : <span className="grid size-20 shrink-0 place-items-center rounded-full bg-[#f7f5f2] font-paper text-2xl text-journal">{m.name.split(' ').map((p) => p[0]).slice(0, 2).join('')}</span>}
            <div className="min-w-0">
              <p className="text-[0.7rem] font-bold tracking-[0.14em] text-journal-accent uppercase">{m.position}</p>
              <p className="mt-1 font-paper text-xl font-semibold text-journal">{m.name}</p>
              {m.affiliation && <p className="mt-1 text-sm text-stone-600">{m.affiliation}{m.country ? `, ${m.country}` : ''}</p>}
              {m.orcid && <p className="mt-1 font-mono text-xs text-stone-500">ORCID {m.orcid}</p>}
              {m.bio && <p className="mt-3 text-sm leading-relaxed text-stone-600">{m.bio}</p>}
            </div>
          </JCard>
        )) : <JCard className="py-12 text-center text-stone-500 md:col-span-2">The editorial board has not been published yet.</JCard>}
      </div>
    </JournalLayout>
  )
}
