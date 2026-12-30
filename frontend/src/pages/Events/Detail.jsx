import { Head, useForm, usePage } from '@inertiajs/react'
import {
  ArrowUpRight, Award, CalendarDays, CircleCheck, Clock, Hourglass, Lock, Mail, MapPin, Ticket, TriangleAlert, Video,
} from 'lucide-react'
import { AppLink } from '../../lib/links'
import { CategoryChip } from '../../components/CategoryChip'
import { categoryStyle, formatMoment, howToEarn } from '../../lib/categories'
import { Badge, Button, ButtonLink, Card, Container, Html, Input, cx } from '../../components/ui'

const naira = (n) => `₦${Number(n).toLocaleString('en-NG', { maximumFractionDigits: 2 })}`

function when(event) {
  const long = { weekday: 'long', day: 'numeric', month: 'long', year: 'numeric' }
  if (event.startsAt) {
    const start = new Date(event.startsAt)
    const time = (d) => d.toLocaleTimeString('en-GB', { hour: 'numeric', minute: '2-digit' })
    let text = `${start.toLocaleDateString('en-GB', long)}, ${time(start)}`
    if (event.endsAt) {
      const end = new Date(event.endsAt)
      text += start.toDateString() === end.toDateString() ? ` – ${time(end)}` : ` – ${end.toLocaleDateString('en-GB', { day: 'numeric', month: 'long', year: 'numeric' })}, ${time(end)}`
    }
    return text
  }
  const d = new Date(`${event.date}T00:00:00`).toLocaleDateString('en-GB', long)
  return event.endDate ? `${d} – ${new Date(`${event.endDate}T00:00:00`).toLocaleDateString('en-GB', { day: 'numeric', month: 'long', year: 'numeric' })}` : d
}

const STATUS_TONE = { ongoing: 'live', cancelled: 'danger', completed: 'neutral' }

function RegisterForm({ signup, initial, urls }) {
  const form = useForm({ first_name: initial.first_name || '', last_name: initial.last_name || '', email: initial.email || '', phone: initial.phone || '' })
  const f = (name) => ({ value: form.data[name], onChange: (e) => form.setData(name, e.target.value), error: form.errors[name] })
  return (
    <form noValidate className="space-y-4" onSubmit={(e) => { e.preventDefault(); form.post(urls.register, { forceFormData: true }) }}>
      <div className="grid grid-cols-2 gap-3">
        <Input label="First name" autoComplete="given-name" required {...f('first_name')} />
        <Input label="Last name" autoComplete="family-name" required {...f('last_name')} />
      </div>
      <Input label="Email" type="email" autoComplete="email" icon={Mail} required {...f('email')} />
      <Input label="Phone (optional)" type="tel" autoComplete="tel" {...f('phone')} />
      <Button type="submit" size="lg" className="w-full" disabled={form.processing}>
        {form.processing ? 'Please wait…' : signup.waitlisting ? <><Hourglass className="size-4.5" aria-hidden />Join the waitlist</>
          : signup.myFee ? <>Register and pay {naira(signup.myFee)}</> : <><CircleCheck className="size-4.5" aria-hidden />Register</>}
      </Button>
    </form>
  )
}

function Resend({ url }) {
  const form = useForm({ email: '' })
  return (
    <details className="group mt-5 border-t border-line pt-4">
      <summary className="cursor-pointer list-none text-sm font-semibold text-stone-600 hover:text-brand-700">Already registered? Get your link again</summary>
      <form noValidate className="mt-3 flex gap-2" onSubmit={(e) => { e.preventDefault(); form.post(url, { forceFormData: true, preserveScroll: true, onSuccess: () => form.reset() }) }}>
        <label htmlFor="resend-email" className="sr-only">The email address you registered with</label>
        <input id="resend-email" type="email" required placeholder="you@example.com" value={form.data.email} onChange={(e) => form.setData('email', e.target.value)}
          className="min-w-0 flex-1 rounded-xl border-0 px-3.5 py-2 text-sm ring-1 ring-stone-300 ring-inset focus:ring-2 focus:ring-brand-500 focus:outline-none" />
        <Button type="submit" size="sm" variant="secondary" disabled={form.processing || !form.data.email}>Email me</Button>
      </form>
    </details>
  )
}

function SignupCard({ event, signup, mine, initial, urls }) {
  const { auth } = usePage().props
  const here = typeof window !== 'undefined' ? window.location.pathname : event.url
  let body
  if (mine && mine.status === 'waitlisted') {
    body = (<><p className="flex items-center gap-2 font-bold"><Hourglass className="size-5 text-amber-600" aria-hidden />You are on the waitlist</p>
      <p className="mt-1 text-sm text-stone-600">We will email you if a place opens.</p>
      <ButtonLink href={mine.url} variant="secondary" className="mt-4 w-full">My registration</ButtonLink></>)
  } else if (mine && mine.confirmed) {
    body = (<><p className="flex items-center gap-2 font-bold text-emerald-800"><CircleCheck className="size-5" aria-hidden />You are registered</p>
      <p className="mt-1 text-sm text-stone-600">Ticket ID <span className="font-mono font-bold text-ink">{mine.ticket}</span></p>
      <ButtonLink href={mine.url} className="mt-4 w-full"><Ticket className="size-4" aria-hidden />My registration</ButtonLink></>)
  } else if (signup.here) {
    body = (
      <>
        <h2 className="text-xl font-extrabold">Register</h2>
        <p className="mt-1 text-sm text-stone-600">
          {signup.isFree ? 'Free to attend.' : signup.isMember
            ? <>Member rate: <strong className="text-ink">{signup.myFee ? naira(signup.myFee) : 'free'}</strong></>
            : <>Fee: <strong className="text-ink">{naira(signup.guestFee)}</strong>
              {signup.memberFee < signup.guestFee && <> · ELTAN members pay {naira(signup.memberFee)}. <a href={`/accounts/login/?next=${encodeURIComponent(here)}`} className="font-semibold text-brand-700 hover:underline">Sign in to use the member rate.</a></>}</>}
        </p>
        <div className="mt-5">
          {signup.closedReason ? (
            <p className="flex items-start gap-2 rounded-xl bg-stone-50 p-3.5 text-sm text-stone-700"><Lock className="mt-0.5 size-4 shrink-0" aria-hidden />{signup.closedReason}</p>
          ) : signup.membersOnlyBlocked ? (
            <>
              <p className="flex items-start gap-2 rounded-xl bg-brand-50 p-3.5 text-sm text-brand-950"><Lock className="mt-0.5 size-4 shrink-0" aria-hidden />This event is for ELTAN members with a current subscription.</p>
              {auth.user ? <ButtonLink href="/subscribe/" className="mt-3 w-full">Renew my membership</ButtonLink>
                : <ButtonLink href={`/accounts/login/?next=${encodeURIComponent(here)}`} className="mt-3 w-full">Sign in to register</ButtonLink>}
            </>
          ) : (
            <>
              {signup.waitlisting && <p className="mb-4 rounded-xl bg-amber-50 p-3 text-sm font-semibold text-amber-900">Fully booked — register to join the waitlist</p>}
              {!signup.waitlisting && signup.openPlaces !== null && signup.openPlaces <= 10 && (
                <p className="mb-4 rounded-xl bg-brand-50 p-3 text-sm font-semibold text-brand-900">Only {signup.openPlaces} place{signup.openPlaces === 1 ? '' : 's'} left</p>
              )}
              <RegisterForm signup={signup} initial={initial} urls={urls} />
              {mine && !mine.confirmed && <p className="mt-3 text-sm text-stone-500">You started registering but the payment was not completed. Register again to retry it.</p>}
            </>
          )}
        </div>
        <Resend url={urls.resend} />
      </>
    )
  } else if (signup.externalUrl) {
    body = (<><h2 className="text-xl font-extrabold">Register</h2>
      <ButtonLink href={signup.externalUrl} external className="mt-4 w-full">Register <ArrowUpRight className="size-4" aria-hidden /></ButtonLink></>)
  } else {
    body = <p className="text-sm text-stone-600">Registration details will be announced.</p>
  }
  return <Card className="p-6">{body}</Card>
}

export default function Detail({ event, speakers, album, signup, mine, initial, urls }) {
  return (
    <>
      <Head title={event.title} />
      <section className="relative overflow-hidden bg-night text-white">
        {event.image && <img src={event.image} alt="" className="absolute inset-0 size-full object-cover opacity-35" />}
        <div aria-hidden className="absolute inset-0 bg-gradient-to-t from-night via-night/70 to-night/30" />
        <Container className="relative py-14 sm:py-20">
          <AppLink href="/events/" className="text-sm font-semibold text-stone-300 hover:text-white">← All events</AppLink>
          <div className="mt-5 flex flex-wrap gap-2">
            {event.category ? <CategoryChip category={event.category} solid /> : <Badge tone="dark">{event.type}</Badge>}
            {event.mode && <Badge tone="dark">{event.mode}</Badge>}
            {event.statusLabel && <Badge tone={STATUS_TONE[event.status] || 'brand'}>{event.statusLabel}</Badge>}
          </div>
          <h1 className="mt-4 max-w-4xl text-4xl font-extrabold tracking-tight text-balance sm:text-5xl">{event.title}</h1>
          {event.summary && <p className="mt-4 max-w-3xl text-lg text-stone-300">{event.summary}</p>}
          <ul className="mt-8 flex flex-wrap gap-x-8 gap-y-3 text-sm">
            <li className="flex items-center gap-2"><CalendarDays className="size-4.5 text-brand-300" aria-hidden />{when(event)}</li>
            {event.location && <li className="flex items-center gap-2"><MapPin className="size-4.5 text-brand-300" aria-hidden />{event.location}</li>}
            {event.online && <li className="flex items-center gap-2"><Video className="size-4.5 text-brand-300" aria-hidden />Online — the link is sent to registrants</li>}
            {event.cpdHours && <li className="flex items-center gap-2"><Clock className="size-4.5 text-brand-300" aria-hidden />{event.cpdHours} CPD hour{event.cpdHours === 1 ? '' : 's'}</li>}
          </ul>
        </Container>
      </section>

      <Container className="grid grid-cols-[minmax(0,1fr)] gap-8 py-10 sm:py-14 lg:grid-cols-[minmax(0,1fr)_23rem]">
        <div className="min-w-0 space-y-8">
          {event.cancelled && (
            <div className="flex gap-3 rounded-2xl bg-red-50 p-5 text-red-950 ring-1 ring-red-200">
              <TriangleAlert className="size-5 shrink-0 text-red-600" aria-hidden />
              <div><p className="font-bold">This event has been cancelled.</p>{event.cancellationNote && <p className="mt-1 text-sm">{event.cancellationNote}</p>}</div>
            </div>
          )}
          <Card className="p-6 sm:p-8"><Html html={event.html} /></Card>

          {speakers.length > 0 && (
            <section>
              <h2 className="mb-4 text-2xl font-extrabold tracking-tight">Speakers</h2>
              <div className="grid gap-4 sm:grid-cols-2">
                {speakers.map((sp) => (
                  <Card key={sp.name} className="flex gap-4 p-5">
                    {sp.photo ? <img src={sp.photo} alt="" loading="lazy" className="size-16 shrink-0 rounded-2xl object-cover" />
                      : <span className="grid size-16 shrink-0 place-items-center rounded-2xl bg-brand-100 text-xl font-extrabold text-brand-700">{sp.name[0]}</span>}
                    <div className="min-w-0">
                      <p className="font-bold">{sp.name}</p>
                      {sp.role && <p className="text-sm text-brand-700">{sp.role}</p>}
                      {sp.bio && <p className="mt-2 text-sm whitespace-pre-line text-stone-600">{sp.bio}</p>}
                    </div>
                  </Card>
                ))}
              </div>
            </section>
          )}

          {album && (
            <section>
              <div className="mb-4 flex items-end justify-between">
                <h2 className="text-2xl font-extrabold tracking-tight">Photos</h2>
                <a href={album.url} className="text-sm font-semibold text-brand-700 hover:underline">See all {album.count} photo{album.count === 1 ? '' : 's'}</a>
              </div>
              <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
                {album.photos.map((p) => (
                  <a key={p.url} href={p.url} className="block aspect-square overflow-hidden rounded-xl bg-stone-100">
                    <img src={p.thumb} alt={p.alt} loading="lazy" className="size-full object-cover transition hover:scale-105" />
                  </a>
                ))}
              </div>
            </section>
          )}
        </div>

        <aside className="space-y-4 lg:sticky lg:top-24 lg:self-start">
          <SignupCard event={event} signup={signup} mine={mine} initial={initial} urls={urls} />
          {event.issuesCertificates && (
            <Card className="flex gap-3 p-5">
              <Award className={cx('size-6 shrink-0', event.category ? categoryStyle(event.category.colour).text : 'text-brand-500')} aria-hidden />
              <div className="space-y-2 text-sm text-stone-600">
                <p className="font-bold text-ink">How to earn your certificate and badge</p>
                <p>{howToEarn(event.category)}</p>
                {event.surveyDeadline && !event.cancelled && (
                  <p>{new Date(event.surveyDeadline) > new Date() ? 'Survey closes' : 'The survey closed on'} <strong className="text-ink">{formatMoment(event.surveyDeadline)}</strong>.</p>
                )}
                <p>{event.cpdHours ? `Worth ${event.cpdHours} CPD hour${event.cpdHours === 1 ? '' : 's'}. ` : ''}Badges are shown on ELTAN members’ dashboards and eProfiles.</p>
              </div>
            </Card>
          )}
        </aside>
      </Container>
    </>
  )
}
