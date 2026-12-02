import { Head } from '@inertiajs/react'
import { Check, CreditCard, Lock, Sparkles, Ticket } from 'lucide-react'
import { formatDate } from '../../lib/format'
import { Alert, ButtonLink, Card, Container, cx } from '../../components/ui'
import DjangoForm from '../../components/DjangoForm'
import { ConferenceBanner, ContactCard, naira } from './shared'

const TYPES = {
  member: 'Member',
  non_member: 'Non-member',
  non_member2: 'International delegate',
  virtual: 'Virtual attendee',
}

/* What this registration will cost. The server works out the same figure again. */
function fee(type, fees) {
  if (type === 'virtual') return fees.virtual
  if (type === 'non_member2') return fees.international
  if (type === 'member') return fees.earlyBird ? fees.memberEarly : fees.member
  return fees.earlyBird ? fees.nonMemberEarly : fees.nonMember
}

const INCLUDED = ['All sessions and keynotes', 'The conference programme and materials', 'Lunch and refreshments', 'A certificate of participation', 'Time with educators from across the country']

export default function Register({ conference, fees, contact, registrationType, isMember, form, action, registeredUrl }) {
  const options = ['member', 'non_member', ...(fees.international != null ? ['non_member2'] : []), 'virtual']
  return (
    <>
      <Head title={`Register: ${conference.title}`} />
      <ConferenceBanner conference={conference} size="lg" eyebrow="Registration" title="Register to attend" back={{ url: conference.url, label: conference.title }} />
      <Container size="lg" className="grid gap-8 py-10 lg:grid-cols-[minmax(0,1fr)_20rem]">
        <div className="min-w-0 space-y-6">
          {registeredUrl && <Alert tone="success">You have already registered and paid for this conference. <a href={registeredUrl} className="font-semibold underline">See your ticket</a>.</Alert>}
          <Card className="p-6 sm:p-8">
            <h2 className="text-lg font-bold">Registering as</h2>
            <div className="mt-3 grid gap-2 sm:grid-cols-2">
              {options.map((type) => {
                const locked = type === 'member' && !isMember
                const chosen = type === registrationType
                const query = { member: 'member', non_member: 'non-member', non_member2: 'international', virtual: 'virtual' }[type]
                return (
                  <ButtonLink key={type} href={locked ? undefined : `${conference.url.replace(/\/$/, '')}/register/?type=${query}`} preserveScroll
                    aria-current={chosen ? 'true' : undefined} aria-disabled={locked || undefined}
                    className={cx('h-auto justify-between rounded-2xl px-4 py-3 text-left', chosen ? 'bg-brand-50 ring-2 ring-brand-500' : 'bg-white ring-1 ring-line', locked && 'pointer-events-none opacity-50')} variant="ghost">
                    <span><span className="block font-semibold">{TYPES[type]}</span><span className="block text-xs font-normal text-stone-500">{locked ? 'For members with a current subscription' : naira(fee(type, fees))}</span></span>
                    {chosen && <Check className="size-5 text-brand-600" aria-hidden />}
                  </ButtonLink>
                )
              })}
            </div>
          </Card>
          <Card className="p-6 sm:p-8">
            <h2 className="text-lg font-bold">Your details</h2>
            <p className="mt-1 text-sm text-stone-600">After this you go to Paystack to pay. Your ticket is emailed once payment is confirmed.</p>
            <div className="mt-6">
              <DjangoForm action={action} parts={[{ form, columns: 2 }]} extra={{ registration_type: registrationType }}
                submit={<><CreditCard className="size-4" aria-hidden />Continue to payment · {naira(fee(registrationType, fees))}</>} />
            </div>
            <p className="mt-4 flex items-center gap-1.5 text-xs text-stone-500"><Lock className="size-3.5" aria-hidden />Payments are processed securely by Paystack.</p>
          </Card>
        </div>
        <aside className="space-y-4">
          <Card className="p-5">
            <p className="flex items-center gap-2 font-bold"><Ticket className="size-4 text-brand-500" aria-hidden />{TYPES[registrationType]}</p>
            <p className="mt-2 text-3xl font-extrabold">{naira(fee(registrationType, fees))}</p>
            {fees.earlyBird && ['member', 'non_member'].includes(registrationType) && <p className="mt-2 flex items-center gap-1.5 text-sm font-semibold text-brand-700"><Sparkles className="size-4" aria-hidden />Early-bird rate until {formatDate(fees.earlyBirdEnds)}</p>}
            <ul className="mt-4 space-y-2 border-t border-line pt-4 text-sm text-stone-600">
              {INCLUDED.map((t) => <li key={t} className="flex gap-2"><Check className="mt-0.5 size-4 shrink-0 text-emerald-600" aria-hidden />{t}</li>)}
            </ul>
          </Card>
          <ContactCard contact={contact} />
        </aside>
      </Container>
    </>
  )
}
