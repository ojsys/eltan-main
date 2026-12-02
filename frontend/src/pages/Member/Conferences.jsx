import { Head } from '@inertiajs/react'
import { Award, CalendarDays, Download, Hourglass, MapPin, Search, Ticket, CreditCard } from 'lucide-react'
import { formatRange } from '../../lib/format'
import { AppLink } from '../../lib/links'
import { Badge, ButtonLink, Card, Container, EmptyState } from '../../components/ui'
import MemberHeader from '../../components/MemberHeader'

const PAYMENT = {
  completed: ['live', 'Payment confirmed'],
  failed: ['danger', 'Payment failed'],
}

function Registration({ r }) {
  const [tone, label] = PAYMENT[r.paymentStatus] || ['neutral', `Payment ${r.paymentStatus}`]
  return (
    <Card as="article" className="grid overflow-hidden sm:grid-cols-[13rem_minmax(0,1fr)]">
      <div className="relative min-h-36 bg-gradient-to-br from-brand-400 to-brand-700">
        {r.image && <img src={r.image} alt="" className="absolute inset-0 size-full object-cover" onError={(e) => { e.currentTarget.style.display = 'none' }} />}
      </div>
      <div className="p-5 sm:p-6">
        <div className="flex flex-wrap gap-2">
          <Badge tone={tone}>{label}</Badge>
          {r.ticket && <Badge tone="neutral"><Ticket className="size-3" aria-hidden />Ticket <span className="font-mono">{r.ticket}</span></Badge>}
        </div>
        <h2 className="mt-3 text-xl font-bold text-balance">{r.title}</h2>
        <p className="mt-1.5 flex flex-wrap items-center gap-x-4 gap-y-1 text-sm text-stone-600">
          <span className="inline-flex items-center gap-1.5"><CalendarDays className="size-4 text-brand-500" aria-hidden />{formatRange(r.start, r.end)}</span>
          <span className="inline-flex items-center gap-1.5"><MapPin className="size-4 text-brand-500" aria-hidden />{r.venue}</span>
        </p>

        <div className="mt-5 rounded-2xl bg-stone-50 p-4">
          <p className="flex items-center gap-2 text-sm font-bold"><Award className="size-4 text-brand-500" aria-hidden />Certificate of Participation</p>
          {r.certificate === 'ready' && (
            <>
              <p className="mt-1 text-sm text-stone-600">Your certificate is ready. It is issued in the name <strong className="text-ink">{r.certificateName}</strong>.</p>
              <ButtonLink href={r.certificateUrl} size="sm" className="mt-3"><Download className="size-4" aria-hidden />Download certificate</ButtonLink>
            </>
          )}
          {r.certificate === 'unpaid' && (
            <p className="mt-1 flex items-center gap-1.5 text-sm text-stone-600"><CreditCard className="size-4" aria-hidden />Available once your payment has been confirmed.</p>
          )}
          {r.certificate === 'pending' && (
            <p className="mt-1 flex items-center gap-1.5 text-sm text-stone-600"><Hourglass className="size-4" aria-hidden />Not released yet. Check back after the conference: yours will appear here.</p>
          )}
        </div>

        <ButtonLink href={r.detailUrl} variant="secondary" size="sm" className="mt-4">View details</ButtonLink>
      </div>
    </Card>
  )
}

export default function Conferences({ registrations, conferencesUrl, lookupUrl }) {
  return (
    <>
      <Head title="My conferences" />
      <MemberHeader title="My conferences" intro="Your tickets, payment status and Certificates of Participation." />
      <Container size="lg" className="space-y-5 py-10">
        {registrations.length ? (
          registrations.map((r) => <Registration key={r.id} r={r} />)
        ) : (
          <EmptyState icon={Ticket} title="No conference registrations yet"
            action={<ButtonLink href={conferencesUrl}>View conferences</ButtonLink>}>
            When you register for an ELTAN conference, your ticket and certificate appear here.
          </EmptyState>
        )}
        <p className="flex items-center gap-2 pt-4 text-sm text-stone-600">
          <Search className="size-4" aria-hidden />
          Registered without an account, or looking for a colleague’s certificate?{' '}
          <AppLink href={lookupUrl} className="font-semibold text-brand-700 hover:underline">Look it up by ticket ID</AppLink>
        </p>
      </Container>
    </>
  )
}
