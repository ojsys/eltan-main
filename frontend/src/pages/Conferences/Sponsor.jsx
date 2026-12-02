import { Head } from '@inertiajs/react'
import { Award, Handshake, HeartHandshake, Megaphone, Send, Users } from 'lucide-react'
import { Card, Container } from '../../components/ui'
import DjangoForm from '../../components/DjangoForm'
import { ConferenceBanner, ContactCard } from './shared'

const WHY = [
  [Users, 'English language teachers and educators from across Nigeria, in one place.'],
  [Megaphone, 'Your brand on banners, the programme, our digital channels and social media.'],
  [Award, 'Formal recognition as a partner in quality English education.'],
  [Handshake, 'Relationships with institutions and decision-makers in education.'],
  [HeartHandshake, 'A direct part in better English teaching in Nigeria.'],
]

export default function Sponsor({ conference, contact, packages, form, action }) {
  return (
    <>
      <Head title={`Sponsor ${conference.title}`} />
      <ConferenceBanner conference={conference} size="lg" eyebrow="Sponsorship" title="Become a sponsor" back={{ url: conference.url, label: conference.title }} />
      <Container size="lg" className="grid gap-8 py-10 lg:grid-cols-[minmax(0,1fr)_20rem]">
        <Card className="min-w-0 p-6 sm:p-8">
          <h2 className="text-lg font-bold">Your sponsorship details</h2>
          <p className="mt-1 text-sm text-stone-600">Our team reviews every application and replies within 2 business days.</p>
          <div className="mt-6">
            <DjangoForm action={action} parts={[{ form, columns: 2 }]} submit={<><Send className="size-4" aria-hidden />Submit application</>} />
          </div>
        </Card>
        <aside className="space-y-4">
          {packages.length > 0 && (
            <Card className="p-5">
              <p className="font-bold">Packages</p>
              <dl className="mt-2 divide-y divide-line text-sm">
                {packages.map((p, i) => <div key={`${p.tier}-${i}`} className="flex justify-between gap-3 py-2"><dt className="text-stone-600">{p.label}</dt><dd className="text-right font-semibold">{p.price}</dd></div>)}
              </dl>
            </Card>
          )}
          <Card className="p-5">
            <p className="font-bold">Why sponsor ELTAN?</p>
            <ul className="mt-3 space-y-3 text-sm text-stone-600">
              {WHY.map(([Icon, text]) => <li key={text} className="flex gap-2.5"><Icon className="mt-0.5 size-4 shrink-0 text-brand-500" aria-hidden />{text}</li>)}
            </ul>
          </Card>
          <ContactCard contact={contact} title="Questions? Reach us" />
        </aside>
      </Container>
    </>
  )
}
