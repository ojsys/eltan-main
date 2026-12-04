import { Head } from '@inertiajs/react'
import { ArrowRight, BadgeCheck, Lock } from 'lucide-react'
import { ButtonLink, Card, Container, Eyebrow } from '../../components/ui'

const BENEFITS = [
  'A badge for every ELTAN webinar you attend, on your dashboard and eProfile',
  'The Yearly Professional Certificate after nine webinars in a year',
  'Your CPD portfolio, with reports for appraisals and promotion',
  'Posting, commenting and connecting in eProfiles',
  'Special Interest Groups, members-only resources and member rates at events',
]

/* What a guest sees on a members-only feature: what it is, and how to join. */
export default function MembersOnly({ feature, benefit, subscribeUrl, lapsed }) {
  return (
    <>
      <Head title="For ELTAN members" />
      <Container size="md" className="py-12 sm:py-16">
        <Card className="overflow-hidden">
          <div className="bg-[linear-gradient(120deg,#1a1a1a,#2b2b2b_45%,#c5630c)] px-6 py-8 text-white sm:px-10">
            <span className="grid size-12 place-items-center rounded-2xl bg-white/15"><Lock className="size-6" aria-hidden /></span>
            <Eyebrow tone="light" className="mt-5">For ELTAN members</Eyebrow>
            <h1 className="mt-2 text-2xl font-extrabold tracking-tight sm:text-3xl">
              {lapsed ? `Renew your membership to use ${feature}` : `${feature[0].toUpperCase()}${feature.slice(1)} ${feature.endsWith('s') ? 'are' : 'is'} for members`}
            </h1>
            <p className="mt-2 max-w-xl text-white/80">{benefit}</p>
          </div>
          <div className="px-6 py-7 sm:px-10">
            <p className="font-bold">{lapsed ? 'Your membership has lapsed. Renewing brings back:' : 'Membership of ELTAN includes:'}</p>
            <ul className="mt-3 space-y-2">
              {BENEFITS.map((b) => (
                <li key={b} className="flex gap-2.5 text-stone-700"><BadgeCheck className="mt-0.5 size-4.5 shrink-0 text-brand-600" aria-hidden />{b}</li>
              ))}
            </ul>
            <div className="mt-7 flex flex-wrap items-center gap-3">
              <ButtonLink href={subscribeUrl}>{lapsed ? 'Renew membership' : 'Become a member'}<ArrowRight className="size-4" aria-hidden /></ButtonLink>
              <span className="text-sm text-stone-500">Your badges and records are kept, and appear as soon as your payment is confirmed.</span>
            </div>
          </div>
        </Card>
      </Container>
    </>
  )
}
