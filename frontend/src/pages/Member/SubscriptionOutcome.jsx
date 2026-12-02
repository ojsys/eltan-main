import { Head } from '@inertiajs/react'
import { ArrowRight, BadgeCheck, Check, Hourglass } from 'lucide-react'
import { ButtonLink, Card, Container, cx } from '../../components/ui'

const PENDING_STEPS = [
  ['Application submitted', 'We have your membership application and payment details.'],
  ['Review', 'The ELTAN team checks your payment and qualification certificate.'],
  ['Confirmation email', 'You’ll get an email as soon as your membership is active.'],
  ['Your certificate', 'Download your ELTAN membership certificate from your dashboard.'],
]

export default function SubscriptionOutcome({ outcome }) {
  const paid = outcome === 'paid'
  return (
    <>
      <Head title={paid ? 'Membership confirmed' : 'Application received'} />
      <Container size="md" className="py-14 sm:py-20">
        <Card className="overflow-hidden text-center">
          <div className={cx('relative px-6 pt-12 pb-10', paid ? 'bg-gradient-to-b from-emerald-50 to-white' : 'bg-gradient-to-b from-brand-50 to-white')}>
            <span className={cx('mx-auto grid size-20 animate-fade-up place-items-center rounded-full text-white shadow-lg',
              paid ? 'bg-emerald-500 shadow-emerald-500/30' : 'bg-brand-500 shadow-brand-500/30')}>
              {paid ? <BadgeCheck className="size-10" aria-hidden /> : <Hourglass className="size-9" aria-hidden />}
            </span>
            <h1 className="mt-6 text-3xl font-extrabold tracking-tight">{paid ? 'Welcome to ELTAN!' : 'Your application is in'}</h1>
            <p className="mx-auto mt-3 max-w-md text-stone-600">
              {paid
                ? 'Your payment went through and your membership is active. A receipt is on its way to your inbox.'
                : 'Thank you for applying. Our registration team will review your details and activate your membership shortly, usually within 1–3 business days.'}
            </p>
          </div>

          {!paid && (
            <ol className="mx-auto max-w-md space-y-4 px-6 pb-4 text-left">
              {PENDING_STEPS.map(([title, body], i) => (
                <li key={title} className="flex gap-3.5">
                  <span className={cx('grid size-7 shrink-0 place-items-center rounded-full text-xs font-bold',
                    i === 0 ? 'bg-emerald-500 text-white' : 'bg-stone-100 text-stone-500')}>
                    {i === 0 ? <Check className="size-3.5" strokeWidth={3} aria-hidden /> : i + 1}
                  </span>
                  <span><span className="block font-semibold">{title}</span><span className="block text-sm text-stone-500">{body}</span></span>
                </li>
              ))}
            </ol>
          )}

          <div className="flex flex-col justify-center gap-3 px-6 pt-6 pb-10 sm:flex-row">
            <ButtonLink href="/dash/" size="lg">Go to my dashboard <ArrowRight className="size-4.5" aria-hidden /></ButtonLink>
            <ButtonLink href={paid ? '/certificates/' : '/profile/update/'} size="lg" variant="secondary">
              {paid ? 'My certificates' : 'Complete your details'}
            </ButtonLink>
          </div>
        </Card>
      </Container>
    </>
  )
}
