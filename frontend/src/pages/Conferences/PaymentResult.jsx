import { Head } from '@inertiajs/react'
import { CircleCheck, Hourglass, Mail, Ticket } from 'lucide-react'
import { ButtonLink, Card, Container } from '../../components/ui'
import { ConferenceBanner } from './shared'

export default function PaymentResult({ conference, registration: r }) {
  return (
    <>
      <Head title={r.paid ? 'Registration confirmed' : 'Registration'} />
      <ConferenceBanner conference={conference} size="md" eyebrow={r.paid ? 'You are registered' : 'Registration'} />
      <Container size="md" className="py-10">
        <Card className="p-6 text-center sm:p-10">
          {r.paid ? <CircleCheck className="mx-auto size-14 text-emerald-600" aria-hidden /> : <Hourglass className="mx-auto size-14 text-amber-600" aria-hidden />}
          <h2 className="mt-4 text-2xl font-extrabold">{r.paid ? 'Payment confirmed' : 'We are still waiting on your payment'}</h2>
          <p className="mt-2 text-stone-600">{r.paid ? `Your place at ${conference.title} is booked.` : 'Once Paystack confirms it, your ticket is emailed to you.'}</p>
          {r.ticket && (
            <div className="mx-auto mt-6 max-w-sm rounded-2xl bg-brand-50 p-5 ring-1 ring-brand-200">
              <p className="flex items-center justify-center gap-1.5 text-sm font-bold text-brand-700"><Ticket className="size-4" aria-hidden />Your ticket ID</p>
              <p className="mt-1 font-mono text-2xl font-extrabold tracking-wider">{r.ticket}</p>
              <p className="mt-1 text-xs text-stone-600">Keep it: you need it at the venue and for your certificate.</p>
            </div>
          )}
          {r.paid && (r.receiptSentTo
            ? <p className="mt-5 flex items-center justify-center gap-1.5 text-sm text-stone-600"><Mail className="size-4" aria-hidden />A receipt has been emailed to {r.receiptSentTo}.</p>
            : <p className="mt-5 text-sm text-amber-700">We could not email your receipt yet. Save your ticket ID above.</p>)}
          {r.reference && <p className="mt-2 text-xs text-stone-400">Payment reference <span className="font-mono">{r.reference}</span></p>}
          <div className="mt-8 flex flex-wrap justify-center gap-2">
            {r.detailUrl && <ButtonLink href={r.detailUrl}>View my registration</ButtonLink>}
            <ButtonLink href={conference.url} variant="secondary">Back to the conference</ButtonLink>
          </div>
        </Card>
      </Container>
    </>
  )
}
