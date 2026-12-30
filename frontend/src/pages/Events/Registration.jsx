import { Head, router, useForm } from '@inertiajs/react'
import {
  CalendarDays, CircleCheck, Clock, CreditCard, Download, ExternalLink, Hourglass, MapPin, Medal, Send, ShieldCheck, UserCheck, Video,
} from 'lucide-react'
import { AppLink } from '../../lib/links'
import { formatDate } from '../../lib/format'
import { Alert, Button, ButtonLink, Card, Container, cx } from '../../components/ui'
import { EventBadge } from '../../components/EventBadge'
import { formatMoment, timeLeft } from '../../lib/categories'

const naira = (n) => `₦${Number(n).toLocaleString('en-NG', { maximumFractionDigits: 2 })}`

function Status({ registration }) {
  if (registration.confirmed) return <span className="inline-flex items-center gap-1.5 rounded-full bg-emerald-50 px-3 py-1 text-sm font-bold text-emerald-800"><CircleCheck className="size-4" aria-hidden />Confirmed</span>
  if (registration.status === 'pending') return <span className="inline-flex items-center gap-1.5 rounded-full bg-amber-50 px-3 py-1 text-sm font-bold text-amber-800"><Clock className="size-4" aria-hidden />Awaiting payment</span>
  if (registration.status === 'waitlisted') return <span className="inline-flex items-center gap-1.5 rounded-full bg-sky-50 px-3 py-1 text-sm font-bold text-sky-800"><Hourglass className="size-4" aria-hidden />On the waitlist</span>
  return <span className="rounded-full bg-stone-100 px-3 py-1 text-sm font-bold text-stone-700">{registration.statusLabel}</span>
}

function Activity({ activity, errors }) {
  const initial = Object.fromEntries(activity.fields.map((f) => [f.name, activity.values?.[f.name] || '']))
  const form = useForm(initial)
  const field = 'block w-full rounded-xl border-0 px-3.5 py-2.5 ring-1 ring-stone-300 ring-inset focus:ring-2 focus:ring-brand-500 focus:outline-none'
  const err = (name) => form.errors[name] || errors[name]
  return (
    <form noValidate className="mt-5 space-y-5" onSubmit={(e) => { e.preventDefault(); form.post(activity.url, { forceFormData: true }) }}>
      {(form.errors.__all__ || errors.__all__) && <Alert tone="error">{form.errors.__all__ || errors.__all__}</Alert>}
      {activity.fields.map((f) => (
        <div key={f.name}>
          <label htmlFor={f.name} className="mb-1.5 block text-sm font-semibold">{f.label}{!f.required && <span className="font-normal text-stone-500"> (optional)</span>}</label>
          {f.kind === 'rating' || f.kind === 'choice' ? (
            <div role="radiogroup" aria-labelledby={f.name} className={cx('flex flex-wrap gap-2', f.kind === 'rating' && 'max-w-sm')}>
              {f.choices.map((c) => (
                <label key={c} className={cx('cursor-pointer rounded-xl px-4 py-2 text-sm font-semibold ring-1 transition',
                  form.data[f.name] === c ? 'bg-ink text-white ring-ink' : 'ring-stone-300 hover:ring-brand-400', f.kind === 'rating' && 'grid flex-1 place-items-center')}>
                  <input type="radio" name={f.name} value={c} checked={form.data[f.name] === c} onChange={() => form.setData(f.name, c)} className="sr-only" />{c}
                </label>
              ))}
            </div>
          ) : f.kind === 'long_text' ? (
            <textarea id={f.name} rows={4} maxLength={4000} value={form.data[f.name]} onChange={(e) => form.setData(f.name, e.target.value)} className={field} />
          ) : (
            <input id={f.name} value={form.data[f.name]} maxLength={f.kind === 'code' ? 40 : 300} autoComplete="off" onChange={(e) => form.setData(f.name, e.target.value)}
              className={cx(field, f.kind === 'code' && 'max-w-xs font-mono tracking-widest uppercase')} />
          )}
          {f.help && <p className="mt-1.5 text-sm text-stone-500">{f.help}</p>}
          {err(f.name) && <p className="mt-1.5 text-sm text-red-700">{err(f.name)}</p>}
        </div>
      ))}
      <Button type="submit" disabled={form.processing}><Send className="size-4" aria-hidden />{form.processing ? 'Sending…' : 'Submit'}</Button>
    </form>
  )
}

/* What the attendee is told before the survey opens. */
function later(activity) {
  const { issuesCertificates, byAttendance, opensAt, closesAt, windowHours, name } = activity
  if (windowHours) {
    return `The ${name.toLowerCase()} opens here when the session ends (${formatMoment(opensAt)}) and closes ${windowHours} hours later, on ${formatMoment(closesAt)}.${issuesCertificates ? ' Note the attendance code announced during the session: you need it to earn your certificate and badge.' : ''}`
  }
  if (byAttendance) {
    return issuesCertificates
      ? 'The organisers will record your attendance. Your certificate appears here, and is emailed to you, once they issue it.'
      : 'The organisers will record your attendance.'
  }
  return `${issuesCertificates ? 'After the session, a short activity will open here. Complete it to receive your certificate.' : 'The post-event activity is not open.'} We will email you when it opens.`
}

export default function Registration({ errors, event, registration, joining, certificate, revoked, activity, urls }) {
  const startText = event.startsAt
    ? new Date(event.startsAt).toLocaleString('en-GB', { weekday: 'long', day: 'numeric', month: 'long', year: 'numeric', hour: 'numeric', minute: '2-digit' })
    : formatDate(event.date, { weekday: 'long', day: 'numeric', month: 'long', year: 'numeric' })

  return (
    <>
      <Head title={`Your registration — ${event.title}`} />
      <section className="border-b border-line bg-white">
        <Container size="md" className="py-8 sm:py-10">
          <p className="text-sm font-semibold text-brand-600">Your registration</p>
          <h1 className="mt-1 text-3xl font-extrabold tracking-tight text-balance">{event.title}</h1>
          <p className="mt-2 flex flex-wrap items-center gap-x-4 gap-y-1 text-sm text-stone-600">
            <span className="inline-flex items-center gap-1.5"><CalendarDays className="size-4 text-brand-500" aria-hidden />{startText}</span>
            <span className="inline-flex items-center gap-1.5"><MapPin className="size-4 text-brand-500" aria-hidden />{event.location}</span>
          </p>
        </Container>
      </section>

      <Container size="md" className="space-y-5 py-8">
        {/* ticket */}
        <Card className="overflow-hidden">
          <div className="flex flex-wrap items-center justify-between gap-3 bg-gradient-to-r from-night to-[#3a210c] px-6 py-5 text-white">
            <div>
              <p className="text-xs font-bold tracking-wider text-brand-300 uppercase">Ticket</p>
              <p className="font-mono text-2xl font-bold tracking-widest">{registration.ticket || '—'}</p>
            </div>
            <Status registration={registration} />
          </div>
          <dl className="grid gap-4 p-6 text-sm sm:grid-cols-3">
            <div><dt className="text-stone-500">Name</dt><dd className="font-semibold">{registration.name}</dd></div>
            {registration.amount && <div><dt className="text-stone-500">Fee</dt><dd className="font-semibold">{naira(registration.amount)}{registration.paid && <span className="text-emerald-700"> · paid</span>}</dd></div>}
            {registration.attended && <div><dt className="text-stone-500">Attendance</dt><dd className="inline-flex items-center gap-1 font-semibold text-emerald-700"><UserCheck className="size-4" aria-hidden />Attended</dd></div>}
          </dl>
          {registration.status === 'pending' && (
            <div className="border-t border-line p-6">
              {registration.offered && <p className="mb-3 text-sm font-medium text-brand-900">A place has opened for you from the waitlist. Pay to confirm it — places go to whoever pays first.</p>}
              <Button onClick={() => router.post(urls.pay)}><CreditCard className="size-4" aria-hidden />Complete payment</Button>
              <p className="mt-2 text-xs text-stone-500">Already paid? Confirmation can take a minute — refresh this page.</p>
            </div>
          )}
          {registration.status === 'waitlisted' && (
            <p className="border-t border-line p-6 text-sm text-stone-600">The event is full. We will email you if a place opens{registration.amount ? ', with a link to pay and confirm it' : ''}.</p>
          )}
        </Card>

        {joining && (
          <Card className="p-6">
            <h2 className="font-bold">Joining details</h2>
            {joining.location && <p className="mt-2 flex items-center gap-2 text-sm"><MapPin className="size-4 text-brand-500" aria-hidden />{joining.location}</p>}
            {joining.link && <ButtonLink href={joining.link} external className="mt-4"><Video className="size-4" aria-hidden />Join the session</ButtonLink>}
            {joining.instructions && <p className="mt-4 text-sm whitespace-pre-line text-stone-700">{joining.instructions}</p>}
          </Card>
        )}

        {certificate ? (
          <Card className="p-6">
            <h2 className="font-bold">{certificate.badge ? 'Your certificate and badge' : 'Your certificate'}</h2>
            <div className="mt-4 flex items-center gap-4">
              {certificate.badge
                ? <AppLink href={certificate.badge.url} className="shrink-0 transition hover:scale-105"><EventBadge badge={certificate.badge} className="size-20" /></AppLink>
                : <span className="grid size-16 shrink-0 place-items-center rounded-full bg-brand-50 text-brand-600"><Medal className="size-7" aria-hidden /></span>}
              <div>
                <p className="font-bold">{certificate.title}</p>
                <p className="text-sm text-stone-500">{certificate.certificateTitle}{certificate.cpdHours ? ` · ${certificate.cpdHours} CPD hour${certificate.cpdHours === 1 ? '' : 's'}` : ''}</p>
                <p className="mt-1 text-xs text-stone-500">Certificate ID <span className="font-mono font-semibold text-ink">{certificate.id}</span> · issued {formatDate(certificate.issuedAt, { day: 'numeric', month: 'long', year: 'numeric' })}</p>
              </div>
            </div>
            <div className="mt-5 flex flex-wrap gap-2">
              <ButtonLink href={certificate.downloadUrl}><Download className="size-4" aria-hidden />Download certificate</ButtonLink>
              {certificate.badge && <ButtonLink href={certificate.badge.url} variant="secondary"><Medal className="size-4" aria-hidden />View and share badge</ButtonLink>}
              <ButtonLink href={certificate.linkedinUrl} external variant="secondary">Add to LinkedIn profile <ExternalLink className="size-3.5" aria-hidden /></ButtonLink>
              <ButtonLink href={certificate.verifyUrl} external variant="ghost"><ShieldCheck className="size-4" aria-hidden />Verification page</ButtonLink>
            </div>
            {!certificate.badge && (
              <p className="mt-5 rounded-2xl bg-brand-50 p-4 text-sm text-brand-950 ring-1 ring-brand-200">
                ELTAN members also get a badge for this event on their dashboard and eProfile, and nine webinar badges in a year earn the Yearly Professional Certificate. Your attendance is kept: join, and it counts.{' '}
                <a href="/subscribe/" className="font-semibold text-brand-700 hover:underline">Become a member</a>
              </p>
            )}
          </Card>
        ) : revoked ? (
          <Alert tone="warning">The certificate for this registration has been withdrawn. Please contact ELTAN if you need help.</Alert>
        ) : activity && (
          <Card className="p-6">
            <h2 className="font-bold">{activity.byAttendance && activity.state === 'later' ? 'Your certificate' : activity.name}</h2>
            {activity.state === 'done' && <p className="mt-2 text-sm text-stone-600">Thank you — your responses were recorded on {formatDate(activity.submittedAt, { day: 'numeric', month: 'long', year: 'numeric' })}.</p>}
            {activity.state === 'open' && (
              <>
                {activity.closesAt && (
                  <Alert tone="warning" className="mt-4">
                    <strong>{timeLeft(activity.closesAt)} left.</strong> This closes on {formatMoment(activity.closesAt)}.
                    {activity.issuesCertificates && !activity.byAttendance && ' After that, the certificate and badge can no longer be earned.'}
                  </Alert>
                )}
                <p className="mt-4 text-sm whitespace-pre-line text-stone-600">{activity.intro || (activity.byAttendance
                  ? 'Tell us how it went. Your certificate does not depend on this form.'
                  : `Complete this short form${activity.issuesCertificates ? ' to receive your certificate' : ''}.`)}</p>
                <Activity activity={activity} errors={errors} />
              </>
            )}
            {activity.state === 'later' && (
              <p className="mt-2 text-sm text-stone-600">{later(activity)}</p>
            )}
            {activity.state === 'missed' && (
              <p className="mt-2 text-sm text-stone-600">
                This closed on {formatMoment(activity.closesAt)}, {activity.windowHours} hours after the session.
                {activity.issuesCertificates && ' The certificate and badge for this event can no longer be earned.'}{' '}
                <AppLink href="/events/" className="font-semibold text-brand-700 hover:underline">See upcoming events</AppLink>
              </p>
            )}
          </Card>
        )}

        <div className="flex flex-col items-center gap-3 pt-4 text-center text-sm text-stone-500">
          {registration.canCancel && (
            <button type="button" className="font-semibold text-red-700 hover:underline"
              onClick={() => window.confirm(registration.status === 'waitlisted' ? 'Leave the waitlist?' : 'Cancel your registration?') && router.post(urls.cancel)}>
              {registration.status === 'waitlisted' ? 'Leave the waitlist' : 'Cancel my registration'}
            </button>
          )}
          <p>Keep this page’s link — it is how you get back to your ticket and certificate. <AppLink href={event.url} className="font-semibold text-brand-700 hover:underline">Event details</AppLink></p>
        </div>
      </Container>
    </>
  )
}
