import { useState } from 'react'
import { Head, router } from '@inertiajs/react'
import { BadgeCheck, CircleX, Search, ShieldAlert } from 'lucide-react'
import { formatDate } from '../../lib/format'
import { Button, Card, Container, Eyebrow } from '../../components/ui'
import { EventBadge } from '../../components/EventBadge'
import { AppLink } from '../../lib/links'

const LONG = { day: 'numeric', month: 'long', year: 'numeric' }

/* Public: is an ELTAN event certificate genuine? */
export default function Verify({ result, lookupUrl }) {
  const [code, setCode] = useState('')
  return (
    <>
      <Head title="Verify an event certificate" />
      <section className="border-b border-line bg-white">
        <Container size="md" className="py-10 sm:py-14">
          <Eyebrow className="mb-3">Verification</Eyebrow>
          <h1 className="text-3xl font-extrabold tracking-tight sm:text-4xl">{result ? `Checking certificate ${result.id}` : 'Check that an ELTAN event certificate is genuine'}</h1>
          <form className="mt-6 flex max-w-lg gap-2" onSubmit={(e) => { e.preventDefault(); if (code.trim()) router.get(lookupUrl, { code: code.trim() }) }}>
            <label htmlFor="cert-code" className="sr-only">Certificate ID</label>
            <input id="cert-code" value={code} onChange={(e) => setCode(e.target.value)} placeholder="e.g. ELTAN-EVT-2027-ABC234"
              className="min-w-0 flex-1 rounded-full border-0 px-5 py-3 font-mono uppercase ring-1 ring-stone-300 focus:ring-2 focus:ring-brand-500 focus:outline-none" />
            <Button type="submit"><Search className="size-4" aria-hidden />Verify</Button>
          </form>
          {!result && <p className="mt-3 max-w-lg text-sm text-stone-500">The ID is printed at the foot of the certificate. Scanning the certificate’s QR code brings you straight to its result.</p>}
        </Container>
      </section>
      {result && (
        <Container size="md" className="py-10">
          {result.state === 'valid' ? (
            <Card className="overflow-hidden">
              <div className="flex items-center gap-3 bg-emerald-600 px-6 py-4 text-white"><BadgeCheck className="size-6" aria-hidden /><p className="text-lg font-bold">Genuine certificate · Issued by ELTAN</p></div>
              <div className="p-6">
                <div className="flex items-center gap-4">
                  {result.badge
                    ? <AppLink href={result.badge.url} className="shrink-0 transition hover:scale-105"><EventBadge badge={result.badge} className="size-16" /></AppLink>
                    : <span className="grid size-14 shrink-0 place-items-center rounded-full bg-emerald-50 text-emerald-600"><BadgeCheck className="size-7" aria-hidden /></span>}
                  <div><p className="font-bold">{result.event}</p><p className="text-sm text-stone-500">{result.certificateTitle}</p></div>
                </div>
                <dl className="mt-6 grid gap-4 text-sm sm:grid-cols-2">
                  <div><dt className="text-stone-500">Issued to</dt><dd className="text-base font-bold">{result.name}</dd></div>
                  <div><dt className="text-stone-500">Certificate ID</dt><dd className="font-mono font-semibold">{result.id}</dd></div>
                  <div><dt className="text-stone-500">{result.kind === 'award' ? 'Award' : 'Event'}</dt><dd className="font-semibold">{result.eventUrl ? <a href={result.eventUrl} className="hover:underline">{result.event}</a> : result.event}</dd></div>
                  {result.held && <div><dt className="text-stone-500">Held</dt><dd className="font-semibold">{formatDate(result.held, LONG)}</dd></div>}
                  {result.cpdHours && <div><dt className="text-stone-500">CPD hours</dt><dd className="font-semibold">{result.cpdHours}</dd></div>}
                  <div><dt className="text-stone-500">Issued on</dt><dd className="font-semibold">{formatDate(result.issuedAt, LONG)}</dd></div>
                </dl>
                <p className="mt-6 text-xs text-stone-500">{result.kind === 'award' ? 'Issued by ELTAN.' : 'Issued after the participant’s attendance at the event was recorded.'}</p>
              </div>
            </Card>
          ) : result.state === 'revoked' ? (
            <Card className="flex gap-4 p-6 ring-1 ring-amber-200"><ShieldAlert className="size-7 shrink-0 text-amber-600" aria-hidden />
              <div><p className="text-lg font-bold">Not valid: this certificate has been withdrawn</p><p className="mt-1 text-stone-600">Certificate <span className="font-mono">{result.id}</span> was issued by ELTAN but is no longer valid.</p></div></Card>
          ) : (
            <Card className="flex gap-4 p-6 ring-1 ring-red-200"><CircleX className="size-7 shrink-0 text-red-600" aria-hidden />
              <div><p className="text-lg font-bold">Not valid: no certificate found</p><p className="mt-1 text-stone-600">There is no ELTAN event certificate with the ID <span className="font-mono">{result.id}</span>. Check it was typed exactly as printed.</p></div></Card>
          )}
        </Container>
      )}
    </>
  )
}
