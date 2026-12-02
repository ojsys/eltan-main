import { Head } from '@inertiajs/react'
import { Award, CreditCard, Download, Hourglass, Mic, Receipt, Ticket } from 'lucide-react'
import { formatDate, formatRange } from '../../lib/format'
import { Badge, ButtonLink, Card, Container } from '../../components/ui'
import { ConferenceBanner, naira } from './shared'

const PAYMENT = { completed: ['live', 'Payment confirmed'], failed: ['danger', 'Payment failed'] }

export default function Registration({ conference, registration: r, backUrl }) {
  const [tone, label] = PAYMENT[r.paymentStatus] || ['neutral', `Payment ${r.paymentStatus}`]
  const rows = [
    ['Registered on', formatDate(r.registeredAt, { day: 'numeric', month: 'long', year: 'numeric', hour: '2-digit', minute: '2-digit' })],
    ['Registration type', r.type],
    ['Amount paid', naira(r.amount)],
    ...(r.reference ? [['Payment reference', <span key="ref" className="font-mono text-sm break-all">{r.reference}</span>]] : []),
    ['Dates', formatRange(conference.start, conference.end)],
    ['Venue', conference.venue || '—'],
  ]
  return (
    <>
      <Head title={`Registration: ${conference.title}`} />
      <ConferenceBanner conference={conference} size="lg" eyebrow="My registration" back={{ url: backUrl, label: 'All my conferences' }}>
        <div className="mt-5 flex flex-wrap gap-2"><Badge tone={tone}>{label}</Badge>{r.presenting && <Badge tone="dark"><Mic className="size-3" aria-hidden />Presenting</Badge>}</div>
      </ConferenceBanner>
      <Container size="lg" className="grid gap-6 py-10 lg:grid-cols-[minmax(0,1fr)_20rem]">
        <div className="min-w-0 space-y-6">
          {r.ticket && (
            <Card className="relative overflow-hidden p-6 sm:p-8">
              <div aria-hidden className="absolute -top-10 -right-10 size-40 rounded-full bg-brand-100" />
              <p className="relative flex items-center gap-2 text-sm font-bold text-brand-700"><Ticket className="size-4" aria-hidden />Your ticket ID</p>
              <p className="relative mt-2 font-mono text-3xl font-extrabold tracking-wider">{r.ticket}</p>
              <p className="relative mt-2 text-sm text-stone-600">Keep this safe. You may be asked for it at the venue, and it is how you get your certificate.</p>
            </Card>
          )}
          <Card className="p-6 sm:p-8">
            <h2 className="text-lg font-bold">Registration</h2>
            <dl className="mt-3 divide-y divide-line">
              {rows.map(([k, v]) => <div key={k} className="grid gap-1 py-3 sm:grid-cols-[12rem_minmax(0,1fr)]"><dt className="text-sm text-stone-500">{k}</dt><dd className="font-semibold">{v}</dd></div>)}
            </dl>
            {r.proofUrl && <ButtonLink href={r.proofUrl} variant="secondary" size="sm" className="mt-4" target="_blank" rel="noopener"><Receipt className="size-4" aria-hidden />View uploaded proof</ButtonLink>}
          </Card>
          {r.presenting && (
            <Card className="p-6 sm:p-8">
              <h2 className="flex items-center gap-2 text-lg font-bold"><Mic className="size-4 text-brand-500" aria-hidden />Your presentation</h2>
              <p className="mt-2 font-semibold">{r.paperTitle || 'Title not provided'}</p>
              {r.paperAbstract && <p className="mt-2 whitespace-pre-line text-stone-600">{r.paperAbstract}</p>}
            </Card>
          )}
        </div>
        <aside>
          <Card className="p-5">
            <p className="flex items-center gap-2 font-bold"><Award className="size-4 text-brand-500" aria-hidden />Certificate of Participation</p>
            {r.certificate === 'ready' ? (
              <>
                <p className="mt-2 text-sm text-stone-600">Ready to download, issued in the name <strong className="text-ink">{r.certificateName}</strong>.</p>
                <ButtonLink href={r.certificateUrl} size="sm" className="mt-3 w-full"><Download className="size-4" aria-hidden />Download certificate</ButtonLink>
                {r.certificateId && <p className="mt-3 text-xs text-stone-500">Certificate ID <span className="font-mono">{r.certificateId}</span></p>}
              </>
            ) : r.certificate === 'unpaid' ? (
              <p className="mt-2 flex gap-1.5 text-sm text-stone-600"><CreditCard className="mt-0.5 size-4 shrink-0" aria-hidden />Available once your payment has been confirmed.</p>
            ) : (
              <p className="mt-2 flex gap-1.5 text-sm text-stone-600"><Hourglass className="mt-0.5 size-4 shrink-0" aria-hidden />Certificates for this conference have not been released yet. Yours will appear here when they are.</p>
            )}
          </Card>
        </aside>
      </Container>
    </>
  )
}
