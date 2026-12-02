import { Head } from '@inertiajs/react'
import { ArrowRight, Award, CircleAlert, CreditCard, Download, History, Hourglass, Plus } from 'lucide-react'
import { formatDate } from '../../lib/format'
import { Badge, ButtonLink, Card, Container, EmptyState } from '../../components/ui'
import MemberHeader from '../../components/MemberHeader'

function Status({ row }) {
  if (row.state === 'download') return <ButtonLink href={row.url} size="sm"><Download className="size-4" aria-hidden />Download</ButtonLink>
  if (row.state === 'pay') return <ButtonLink href={row.url} size="sm" variant="secondary"><CreditCard className="size-4" aria-hidden />Complete payment</ButtonLink>
  const text = {
    pending: [Hourglass, 'Awaiting qualification verification', 'text-amber-800 bg-amber-50'],
    rejected: [CircleAlert, 'Qualification not approved. Contact support', 'text-red-800 bg-red-50'],
    unavailable: [History, 'Membership year ended', 'text-stone-600 bg-stone-100'],
  }[row.state]
  const [Icon, label, tone] = text
  return <span className={`inline-flex items-center gap-1.5 rounded-full px-3 py-1.5 text-xs font-semibold ${tone}`}><Icon className="size-3.5" aria-hidden />{label}</span>
}

function Certificate({ row, highlight }) {
  return (
    <Card className={highlight ? 'overflow-hidden' : 'p-5'}>
      {highlight && (
        <div className="flex items-center gap-4 bg-gradient-to-r from-brand-500 to-brand-700 px-6 py-5 text-white">
          <span className="grid size-12 place-items-center rounded-full bg-white/15"><Award className="size-6" aria-hidden /></span>
          <div>
            <p className="text-sm text-brand-100">Current membership</p>
            <p className="text-xl font-extrabold">ELTAN year {row.year}</p>
          </div>
        </div>
      )}
      <div className={highlight ? 'p-6' : ''}>
        {!highlight && (
          <div className="mb-3 flex items-center justify-between gap-3">
            <p className="font-bold">ELTAN year {row.year}</p>
            <Badge tone={row.paymentStatus === 'paid' ? 'live' : 'neutral'}>{row.paymentStatus === 'paid' ? 'Paid' : row.paymentStatus}</Badge>
          </div>
        )}
        <dl className="grid grid-cols-2 gap-4 text-sm sm:grid-cols-3">
          <div><dt className="text-stone-500">{highlight ? 'Valid until' : 'Period'}</dt><dd className="font-semibold">{highlight ? formatDate(row.end) : `${formatDate(row.start)} – ${formatDate(row.end)}`}</dd></div>
          <div><dt className="text-stone-500">State chapter</dt><dd className="font-semibold">{row.chapter || '—'}</dd></div>
          <div><dt className="text-stone-500">Membership</dt><dd className="font-semibold">{row.type}</dd></div>
        </dl>
        <div className="mt-5"><Status row={row} /></div>
      </div>
    </Card>
  )
}

export default function Certificates({ current, past, missingYears, subscribeUrl }) {
  return (
    <>
      <Head title="My certificates" />
      <MemberHeader title="My certificates" intro="Download your ELTAN membership certificate for each year you were a member." />
      <Container size="lg" className="space-y-10 py-10">
        {current && (
          <section>
            <Certificate row={current} highlight />
            {current.state === 'pending' && <p className="mt-3 text-sm text-stone-600">Your certificate can be downloaded once your qualification is verified. We’ll email you.</p>}
          </section>
        )}

        {missingYears.length > 0 && (
          <section>
            <h2 className="text-lg font-bold">Missed a year?</h2>
            <p className="mt-1 text-sm text-stone-600">You can subscribe for past ELTAN years, up to five years back.</p>
            <div className="mt-4 flex flex-wrap gap-2">
              {missingYears.map((y) => (
                <ButtonLink key={y.year} href={y.url} variant="secondary" size="sm"><Plus className="size-4" aria-hidden />ELTAN year {y.year}</ButtonLink>
              ))}
            </div>
          </section>
        )}

        {past.length > 0 && (
          <section>
            <h2 className="mb-4 text-lg font-bold">{current ? 'Previous years' : 'Your memberships'}</h2>
            <div className="grid gap-4 md:grid-cols-2">
              {past.map((row) => <Certificate key={row.id} row={row} />)}
            </div>
          </section>
        )}

        {!current && !past.length && (
          <EmptyState icon={Award} title="No certificates yet"
            action={<ButtonLink href={subscribeUrl}>Become a member <ArrowRight className="size-4" aria-hidden /></ButtonLink>}>
            Your membership certificate appears here once your membership is active.
          </EmptyState>
        )}
      </Container>
    </>
  )
}
