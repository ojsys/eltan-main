import { Head } from '@inertiajs/react'
import { BadgeCheck, Clock, Layers } from 'lucide-react'
import { Card, Container, Eyebrow } from '../../components/ui'
import PortfolioEntry from '../../components/PortfolioEntry'

const hours = (n) => Number(n || 0).toLocaleString('en', { maximumFractionDigits: 1 })

/* A member's portfolio as the person they shared the link with sees it. */
export default function Shared({ member, headline, bio, entries, summary }) {
  return (
    <>
      <Head title={`${member.name} — Portfolio`} />
      <section className="relative overflow-hidden border-b border-line bg-white">
        <div aria-hidden className="pointer-events-none absolute -top-32 right-[-10%] size-[30rem] rounded-full bg-brand-100/60 blur-3xl" />
        <Container size="lg" className="relative py-12 sm:py-16">
          <Eyebrow className="mb-3">Professional portfolio</Eyebrow>
          <h1 className="text-4xl font-extrabold tracking-tight">{member.name}</h1>
          {headline && <p className="mt-3 text-lg text-stone-600">{headline}</p>}
        </Container>
      </section>
      <Container size="lg" className="space-y-6 py-10">
        {bio && <Card className="p-6"><p className="leading-relaxed whitespace-pre-line text-stone-700">{bio}</p></Card>}
        <div className="grid grid-cols-3 gap-4">
          {[[Layers, summary.count, 'Achievements'], [Clock, hours(summary.totalHours), 'CPD hours'], [BadgeCheck, hours(summary.verifiedHours), 'Verified by ELTAN']].map(([Icon, value, label]) => (
            <Card key={label} className="p-5">
              <Icon className="size-5 text-brand-500" aria-hidden />
              <p className="mt-3 text-2xl font-extrabold sm:text-3xl">{value}</p>
              <p className="text-sm text-stone-500">{label}</p>
            </Card>
          ))}
        </div>
        <Card className="px-5 sm:px-7">
          {entries.length
            ? <ul className="divide-y divide-line">{entries.map((entry, i) => <PortfolioEntry key={`${entry.title}-${i}`} entry={entry} />)}</ul>
            : <p className="py-8 text-center text-stone-500">Nothing to show yet.</p>}
        </Card>
        <p className="text-center text-xs leading-relaxed text-stone-500">
          Entries marked <strong>Verified by ELTAN</strong> come from the English Language Teachers Association of Nigeria’s own records.
          <strong> Self-reported</strong> entries were added by the member and have not been checked by ELTAN.
        </p>
      </Container>
    </>
  )
}
