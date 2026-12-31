import { Head } from '@inertiajs/react'
import {
  Award, BedDouble, CalendarClock, Check, CircleCheck, Clock, ExternalLink, FileText, Globe, Mail, MapPin, Phone, Sparkles, Star, Ticket, Users, Wallet,
} from 'lucide-react'
import { formatDate, formatRange } from '../../lib/format'
import { AppLink } from '../../lib/links'
import { Badge, ButtonLink, Card, Container, Eyebrow, Html, cx } from '../../components/ui'
import { PhotoShowcase } from '../../components/PhotoShowcase'
import { ConferenceBanner, ContactCard, naira } from './shared'

const LONG = { weekday: 'long', day: 'numeric', month: 'long' }

function Section({ id, eyebrow, title, intro, children, className }) {
  return (
    <section id={id} className={cx('scroll-mt-32 py-12 sm:py-16', className)}>
      <Eyebrow className="mb-2">{eyebrow}</Eyebrow>
      <h2 className="text-2xl font-extrabold tracking-tight sm:text-3xl">{title}</h2>
      {intro && <p className="mt-2 max-w-2xl text-stone-600">{intro}</p>}
      <div className="mt-8">{children}</div>
    </section>
  )
}

function Avatar({ image, name, className }) {
  const initials = name.split(/\s+/).filter(Boolean).slice(0, 2).map((w) => w[0]).join('').toUpperCase()
  return image
    ? <img src={image} alt="" className={cx('object-cover', className)} />
    : <span className={cx('grid place-items-center bg-gradient-to-br from-brand-300 to-brand-600 font-bold text-white', className)}>{initials}</span>
}

function RegisterButtons({ urls, fees, light }) {
  const v = light ? 'white' : 'primary'
  return (
    <div className="flex flex-wrap gap-2">
      <ButtonLink href={urls.member} variant={v}>Register as a member</ButtonLink>
      <ButtonLink href={urls.nonMember} variant={light ? 'outlineLight' : 'secondary'}>Non-member</ButtonLink>
      {fees.international != null && <ButtonLink href={urls.international} variant={light ? 'outlineLight' : 'secondary'}>International delegate</ButtonLink>}
      <ButtonLink href={urls.virtual} variant={light ? 'outlineLight' : 'secondary'}>Attend virtually</ButtonLink>
    </div>
  )
}

function Fees({ fees }) {
  const rows = [
    ['Member', fees.earlyBird ? fees.memberEarly : fees.member, fees.earlyBird && fees.member],
    ['Non-member', fees.earlyBird ? fees.nonMemberEarly : fees.nonMember, fees.earlyBird && fees.nonMember],
    ...(fees.international != null ? [['International delegate', fees.international]] : []),
    ['Virtual attendee', fees.virtual],
  ]
  return (
    <>
      {fees.earlyBird && <Badge className="mb-3"><Sparkles className="size-3" aria-hidden />Early-bird rates until {formatDate(fees.earlyBirdEnds)}</Badge>}
      <dl className="divide-y divide-line">
        {rows.map(([label, price, was]) => (
          <div key={label} className="flex items-baseline justify-between gap-4 py-2.5">
            <dt className="text-sm text-stone-600">{label}</dt>
            <dd className="text-right"><span className="font-bold">{naira(price)}</span>{was ? <span className="ml-2 text-xs text-stone-400 line-through">{naira(was)}</span> : null}</dd>
          </div>
        ))}
      </dl>
    </>
  )
}

function Schedule({ schedule }) {
  const days = []
  schedule.forEach((item) => {
    const last = days[days.length - 1]
    if (last && last.date === item.date) last.items.push(item)
    else days.push({ date: item.date, items: [item] })
  })
  return (
    <div className="space-y-8">
      {days.map((day, n) => (
        <div key={day.date}>
          <p className="mb-3 text-sm font-bold"><span className="mr-2 rounded-full bg-brand-500 px-2.5 py-0.5 text-xs text-white">Day {n + 1}</span>{formatDate(day.date, LONG)}</p>
          <ol className="space-y-3 border-l-2 border-brand-100 pl-5">
            {day.items.map((item) => (
              <li key={`${item.start}${item.title}`} className="relative">
                <span aria-hidden className="absolute top-2 -left-[1.6rem] size-2.5 rounded-full bg-brand-500 ring-4 ring-paper" />
                <Card className="p-4 sm:flex sm:gap-5">
                  <p className="shrink-0 font-mono text-sm font-semibold text-brand-700 sm:w-28">{item.start}–{item.end}</p>
                  <div>
                    <p className="font-semibold">{item.title}</p>
                    <p className="mt-0.5 text-sm text-stone-500">{[item.location, item.speaker].filter(Boolean).join(' · ')}</p>
                    {item.description && <p className="mt-2 text-sm text-stone-600">{item.description}</p>}
                  </div>
                </Card>
              </li>
            ))}
          </ol>
        </div>
      ))}
    </div>
  )
}

function Packages({ packages }) {
  const tiers = packages.filter((p) => !['inkind', 'custom'].includes(p.tier))
  const other = packages.filter((p) => ['inkind', 'custom'].includes(p.tier))
  return (
    <>
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {tiers.map((p, i) => (
          <Card key={`${p.tier}-${i}`} className={cx('relative flex flex-col p-6', p.featured && 'ring-2 ring-brand-500')}>
            {p.featured && <Badge className="absolute -top-3 left-6 bg-brand-500 text-white ring-brand-500"><Star className="size-3" aria-hidden />Most inclusive</Badge>}
            <p className="font-bold">{p.label}</p>
            <p className="mt-1 text-xl font-extrabold text-brand-700">{p.price}</p>
            <ul className="mt-4 flex-1 space-y-2 text-sm text-stone-600">
              {p.benefits.map((b) => <li key={b} className="flex gap-2"><Check className="mt-0.5 size-4 shrink-0 text-emerald-600" aria-hidden />{b}</li>)}
            </ul>
            <ButtonLink href={p.url} variant={p.featured ? 'primary' : 'secondary'} size="sm" className="mt-5">{p.cta}</ButtonLink>
          </Card>
        ))}
      </div>
      {other.length > 0 && (
        <div className="mt-4 grid gap-4 sm:grid-cols-2">
          {other.map((p, i) => (
            <Card key={`${p.tier}-${i}`} className="flex flex-col p-6 sm:flex-row sm:items-start sm:gap-6">
              <div className="flex-1">
                <p className="font-bold">{p.label}</p>
                <ul className="mt-2 space-y-1 text-sm text-stone-600">{p.benefits.map((b) => <li key={b}>{b}</li>)}</ul>
              </div>
              <ButtonLink href={p.url} variant="secondary" size="sm" className="mt-4 sm:mt-0">{p.cta}</ButtonLink>
            </Card>
          ))}
        </div>
      )}
    </>
  )
}

export default function Detail({ conference, fees, contact, registration, speakers, schedule, gallery, packages, partners, loc, accommodations, documents, urls }) {
  const nav = [
    ['overview', 'Overview'],
    gallery && ['photos', 'Photos'],
    conference.subThemes && ['sub-themes', 'Sub-themes'],
    conference.cfp && ['call-for-papers', 'Call for papers'],
    ['speakers', 'Speakers'],
    ['schedule', 'Schedule'],
    ['sponsors', 'Sponsors'],
    ['loc', 'Organising committee'],
    accommodations.length > 0 && ['accommodation', 'Accommodation'],
    documents.length > 0 && ['documents', 'Documents'],
  ].filter(Boolean)
  return (
    <>
      <Head title={conference.title} />
      <ConferenceBanner conference={conference} eyebrow="ELTAN Annual Conference">
        {conference.theme && <p className="mt-5 max-w-3xl text-lg text-white/90 italic sm:text-xl">“{conference.theme}”</p>}
        <div className="mt-8 flex flex-wrap items-center gap-3">
          {registration ? (
            <ButtonLink href={registration.url} variant="white"><Ticket className="size-4" aria-hidden />{registration.paid ? 'You are registered: view your ticket' : 'Your registration'}</ButtonLink>
          ) : conference.open ? <RegisterButtons urls={urls} fees={fees} light /> : <Badge tone="dark">Registration is closed</Badge>}
          {conference.certificatesReleased && <ButtonLink href={urls.certificates} variant="outlineLight"><Award className="size-4" aria-hidden />Get your certificate</ButtonLink>}
        </div>
      </ConferenceBanner>

      <nav aria-label="On this page" className="sticky top-16 z-20 border-b border-line bg-white/90 backdrop-blur">
        <Container className="flex gap-1 overflow-x-auto overflow-y-hidden py-2">
          {nav.map(([id, label]) => <a key={id} href={`#${id}`} className="shrink-0 rounded-full px-3.5 py-1.5 text-sm font-semibold text-stone-600 hover:bg-stone-100 hover:text-ink">{label}</a>)}
        </Container>
      </nav>

      <Container>
        <section id="overview" className="grid scroll-mt-32 gap-8 py-12 sm:py-16 lg:grid-cols-[minmax(0,1fr)_22rem]">
          <div className="min-w-0">
            <Eyebrow className="mb-2">Overview</Eyebrow>
            <div className="mb-6 grid gap-3 sm:grid-cols-3">
              {[[CalendarClock, 'Dates', formatRange(conference.start, conference.end)], [MapPin, 'Venue', conference.venue], [Ticket, 'Registration', formatRange(conference.registrationStart, conference.registrationEnd)]].map(([Icon, label, value]) => (
                <Card key={label} className="p-4"><Icon className="size-5 text-brand-500" aria-hidden /><p className="mt-2 text-xs text-stone-500">{label}</p><p className="font-semibold">{value}</p></Card>
              ))}
            </div>
            {conference.description ? <Html html={conference.description} /> : <p className="text-stone-500">Details are on the way.</p>}
          </div>
          <aside className="space-y-4 lg:sticky lg:top-36 lg:self-start">
            <Card className="p-5">
              <p className="mb-3 flex items-center gap-2 font-bold"><Wallet className="size-4 text-brand-500" aria-hidden />Registration fees</p>
              <Fees fees={fees} />
              {conference.open && !registration && <ButtonLink href={urls.member} className="mt-4 w-full">Register now</ButtonLink>}
            </Card>
            <ContactCard contact={contact} title="Conference contact" />
          </aside>
        </section>

        {gallery && (
          <Section id="photos" eyebrow="Gallery" title="Photos from the conference" className="border-t border-line">
            <PhotoShowcase photos={gallery.photos} count={gallery.count} url={gallery.url} />
            <ButtonLink href={gallery.url} variant="secondary" className="mt-6">See all {gallery.count} photos</ButtonLink>
          </Section>
        )}

        {conference.subThemes && (
          <Section id="sub-themes" eyebrow="Sub-themes" title="What the conference will cover" className="border-t border-line">
            <Card className="p-6 sm:p-8"><Html html={conference.subThemes} /></Card>
          </Section>
        )}

        {conference.cfp && (
          <Section id="call-for-papers" eyebrow="Call for papers" title="Abstract submission guidelines" className="border-t border-line">
            <Card className="p-6 sm:p-8">
              <Html html={conference.cfp} />
              {conference.abstractUrl && <ButtonLink href={conference.abstractUrl} className="mt-6" target="_blank" rel="noopener"><FileText className="size-4" aria-hidden />Submit an abstract<ExternalLink className="size-3.5" aria-hidden /></ButtonLink>}
            </Card>
          </Section>
        )}

        <Section id="speakers" eyebrow="Speakers" title="Meet the speakers" className="border-t border-line">
          {speakers.length ? (
            <div className="grid grid-cols-2 gap-4 sm:grid-cols-3 lg:grid-cols-4">
              {speakers.map((s) => (
                <Card key={s.name} className="overflow-hidden">
                  <Avatar image={s.image} name={s.name} className="aspect-square w-full text-3xl" />
                  <div className="p-4"><p className="font-bold">{s.name}</p><p className="text-sm text-brand-700">{s.title}</p>{s.talk && <p className="mt-1.5 text-sm text-stone-600 italic">{s.talk}</p>}</div>
                </Card>
              ))}
            </div>
          ) : <p className="text-stone-500">Speakers will be announced soon.</p>}
        </Section>

        <Section id="schedule" eyebrow="Programme" title="Conference schedule" className="border-t border-line">
          {schedule.length ? <Schedule schedule={schedule} /> : <p className="text-stone-500">The programme will be published closer to the date.</p>}
        </Section>

        <Section id="sponsors" eyebrow="Sponsors" title="Partner with ELTAN" intro="Put your organisation in front of English language teachers and educators from across Nigeria." className="border-t border-line">
          {packages.length ? <Packages packages={packages} /> : (
            <Card className="flex flex-wrap items-center justify-between gap-4 p-6"><p className="text-stone-600">Sponsorship packages will be published soon. Interested already?</p><ButtonLink href={urls.sponsor}>Apply to sponsor</ButtonLink></Card>
          )}
          {partners.length > 0 && (
            <div className="mt-10">
              <p className="text-center text-sm font-bold tracking-wide text-stone-500 uppercase">Thank you to our partners</p>
              <div className="mt-5 flex flex-wrap items-center justify-center gap-6">
                {partners.map((p) => (
                  <a key={p.name} href={p.website || undefined} target="_blank" rel="noopener" title={`${p.name} · ${p.level}`} className="grid h-20 w-40 place-items-center rounded-2xl bg-white p-3 ring-1 ring-line">
                    {p.logo ? <img src={p.logo} alt={p.name} className="max-h-full max-w-full object-contain" /> : <span className="text-sm font-semibold">{p.name}</span>}
                  </a>
                ))}
              </div>
            </div>
          )}
        </Section>

        <Section id="loc" eyebrow="Organisers" title="Local Organising Committee" className="border-t border-line">
          {loc.length ? (
            <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
              {loc.map((m) => (
                <Card key={`${m.name}${m.role}`} className="flex items-center gap-4 p-4">
                  <Avatar image={m.image} name={m.name} className="size-16 shrink-0 rounded-full text-lg" />
                  <div className="min-w-0">
                    <p className="font-bold">{m.name}</p><p className="text-sm text-brand-700">{m.role}</p>
                    {m.organization && <p className="truncate text-xs text-stone-500">{m.organization}</p>}
                    {m.email && <a href={`mailto:${m.email}`} className="mt-0.5 inline-flex items-center gap-1 text-xs text-stone-500 hover:text-brand-700"><Mail className="size-3" aria-hidden />{m.email}</a>}
                  </div>
                </Card>
              ))}
            </div>
          ) : <p className="text-stone-500">The committee will be announced soon.</p>}
        </Section>

        {accommodations.length > 0 && (
          <Section id="accommodation" eyebrow="Where to stay" title="Accommodation options" className="border-t border-line">
            <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
              {accommodations.map((a) => (
                <Card key={a.name} className={cx('flex flex-col overflow-hidden', a.recommended && 'ring-2 ring-brand-400')}>
                  <div className="relative h-40 bg-gradient-to-br from-stone-200 to-stone-300">
                    {a.image ? <img src={a.image} alt="" className="size-full object-cover" /> : <BedDouble className="absolute inset-0 m-auto size-10 text-stone-400" aria-hidden />}
                    {a.recommended && <Badge className="absolute top-3 left-3 bg-brand-500 text-white ring-brand-500"><CircleCheck className="size-3" aria-hidden />ELTAN recommended</Badge>}
                  </div>
                  <div className="flex flex-1 flex-col p-5">
                    <p className="font-bold">{a.name}</p>
                    <ul className="mt-2 space-y-1.5 text-sm text-stone-600">
                      {a.distance && <li className="flex gap-2"><MapPin className="mt-0.5 size-4 shrink-0 text-brand-500" aria-hidden />{a.distance}</li>}
                      {a.price && <li className="flex gap-2"><Wallet className="mt-0.5 size-4 shrink-0 text-brand-500" aria-hidden />{a.price}</li>}
                      {a.rooms && <li className="flex gap-2"><BedDouble className="mt-0.5 size-4 shrink-0 text-brand-500" aria-hidden />{a.rooms}</li>}
                      {a.address && <li className="text-xs text-stone-500">{a.address}</li>}
                    </ul>
                    {a.deadline && <p className="mt-3 flex items-center gap-1.5 rounded-xl bg-amber-50 px-3 py-2 text-xs font-semibold text-amber-800"><Clock className="size-3.5" aria-hidden />Book by {formatDate(a.deadline, { day: 'numeric', month: 'long', year: 'numeric' })} for conference rates</p>}
                    {a.notes && <p className="mt-3 text-sm text-stone-600">{a.notes}</p>}
                    <div className="mt-auto flex flex-wrap gap-x-4 gap-y-1 pt-4 text-sm font-semibold">
                      {a.phone && <a href={`tel:${a.phone}`} className="inline-flex items-center gap-1 text-brand-700 hover:underline"><Phone className="size-3.5" aria-hidden />{a.phone}</a>}
                      {a.email && <a href={`mailto:${a.email}`} className="inline-flex items-center gap-1 text-brand-700 hover:underline"><Mail className="size-3.5" aria-hidden />Email</a>}
                      {a.website && <a href={a.website} target="_blank" rel="noopener" className="inline-flex items-center gap-1 text-brand-700 hover:underline"><Globe className="size-3.5" aria-hidden />Website</a>}
                    </div>
                  </div>
                </Card>
              ))}
            </div>
          </Section>
        )}

        {documents.length > 0 && (
          <Section id="documents" eyebrow="Downloads" title="Conference documents" className="border-t border-line">
            <div className="grid gap-3 sm:grid-cols-2">
              {documents.map((d) => (
                <a key={d.url} href={d.url} target="_blank" rel="noopener" className="flex items-center gap-3 rounded-2xl bg-white p-4 ring-1 ring-line hover:ring-brand-300">
                  <FileText className="size-5 shrink-0 text-brand-500" aria-hidden /><span className="font-semibold">{d.title}</span><ExternalLink className="ml-auto size-4 text-stone-400" aria-hidden />
                </a>
              ))}
            </div>
          </Section>
        )}
      </Container>

      {conference.open && !registration && (
        <section className="bg-brand-500 text-white">
          <Container className="flex flex-col items-start justify-between gap-6 py-12 md:flex-row md:items-center">
            <div><h2 className="text-2xl font-extrabold sm:text-3xl">Join us at {conference.title}</h2><p className="mt-1 flex items-center gap-1.5 text-white/85"><Users className="size-4" aria-hidden />Registration closes {formatDate(conference.registrationEnd, { day: 'numeric', month: 'long', year: 'numeric' })}.</p></div>
            <RegisterButtons urls={urls} fees={fees} light />
          </Container>
        </section>
      )}
      <p className="sr-only"><AppLink href="/conferences/">All conferences</AppLink></p>
    </>
  )
}
