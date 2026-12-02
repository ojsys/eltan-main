import { useState } from 'react'
import { Head } from '@inertiajs/react'
import { Award, BadgeCheck, CalendarCheck, Download, IdCard, LifeBuoy, Mail } from 'lucide-react'
import { csrfToken } from '../../lib/csrf'
import { AppLink } from '../../lib/links'
import { Button, Card, Container, PageHero } from '../../components/ui'

/*
 * Native form posts, not Inertia visits: a ticket ID that matches comes back
 * as the certificate file itself, which the browser has to download.
 */
function NativeForm({ action, children, onSubmit }) {
  return (
    <form method="post" action={action} onSubmit={onSubmit}>
      <input type="hidden" name="csrfmiddlewaretoken" value={csrfToken()} />
      {children}
    </form>
  )
}

export default function CertificateLookup({ conferences, email, ticketId, action, conferencesUrl }) {
  const [busy, setBusy] = useState(false)
  // A download leaves the page where it is, so the button must not stay disabled.
  const submitted = () => { setBusy(true); setTimeout(() => setBusy(false), 4000) }
  return (
    <>
      <Head title="Download your conference certificate" />
      <PageHero eyebrow="Conference" title="Download your certificate" intro="Enter your ticket ID to get your Certificate of Participation. No account needed." />
      <Container size="lg" className="grid gap-8 py-10 lg:grid-cols-[minmax(0,1fr)_20rem]">
        <div className="min-w-0 space-y-6">
          <Card className="p-6 sm:p-8">
            <p className="flex items-center gap-2 text-lg font-bold"><Award className="size-5 text-brand-500" aria-hidden />Enter your ticket ID</p>
            <p className="mt-1 text-sm text-stone-600">It is on the registration receipt we emailed when your payment was confirmed.</p>
            <NativeForm action={action} onSubmit={submitted}>
              <label htmlFor="ticket_id" className="sr-only">Ticket ID</label>
              <input id="ticket_id" name="ticket_id" defaultValue={ticketId} placeholder="ELTAN-2026-A1B2C3" autoComplete="off" autoCapitalize="characters" spellCheck="false" required
                className="mt-5 block w-full rounded-2xl border-0 px-5 py-4 text-center font-mono text-xl tracking-[0.15em] uppercase ring-2 ring-stone-200 focus:ring-brand-500 focus:outline-none" />
              <Button type="submit" size="lg" className="mt-4 w-full" disabled={busy}><Download className="size-4.5" aria-hidden />{busy ? 'Preparing your certificate…' : 'Download my certificate'}</Button>
            </NativeForm>
          </Card>
          <Card className="p-6 sm:p-8">
            <p className="flex items-center gap-2 font-bold"><Mail className="size-4 text-brand-500" aria-hidden />I no longer have my ticket ID</p>
            <p className="mt-1 text-sm text-stone-600">Enter the email address you registered with and we will send you a secure download link. It works for seven days.</p>
            <NativeForm action={action}>
              <div className="mt-4 flex flex-col gap-2 sm:flex-row">
                <label htmlFor="email" className="sr-only">Email address</label>
                <input id="email" name="email" type="email" defaultValue={email} autoComplete="email" placeholder="you@example.com" required
                  className="min-w-0 flex-1 rounded-full border-0 px-4 py-2.5 ring-1 ring-stone-300 focus:ring-2 focus:ring-brand-500 focus:outline-none" />
                <Button type="submit" variant="secondary">Email me a link</Button>
              </div>
            </NativeForm>
          </Card>
        </div>
        <aside className="space-y-4 text-sm">
          <Card className="space-y-4 p-5">
            <p className="font-bold">Good to know</p>
            <p className="flex gap-2.5 text-stone-600"><BadgeCheck className="mt-0.5 size-4 shrink-0 text-brand-500" aria-hidden />Certificates go to attendees whose payment has been confirmed.</p>
            <div className="flex gap-2.5 text-stone-600"><CalendarCheck className="mt-0.5 size-4 shrink-0 text-brand-500" aria-hidden />
              <div>Released after the conference. {conferences.length ? <>Available now for: <ul className="mt-1 list-disc pl-4 font-semibold text-ink">{conferences.map((c) => <li key={c}>{c}</li>)}</ul></> : 'None have been released yet.'}</div>
            </div>
            <p className="flex gap-2.5 text-stone-600"><IdCard className="mt-0.5 size-4 shrink-0 text-brand-500" aria-hidden /><span>ELTAN members: yours is already on your <AppLink href={conferencesUrl} className="font-semibold text-brand-700 hover:underline">conferences page</AppLink>.</span></p>
            <p className="flex gap-2.5 text-stone-600"><LifeBuoy className="mt-0.5 size-4 shrink-0 text-brand-500" aria-hidden /><span>Still stuck? Email <a href="mailto:info@eltanigeria.org" className="font-semibold text-brand-700 hover:underline">info@eltanigeria.org</a> with the name and email you registered under.</span></p>
          </Card>
        </aside>
      </Container>
    </>
  )
}
