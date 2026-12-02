import { useState } from 'react'
import { Head, router } from '@inertiajs/react'
import { Award, BadgeCheck, CircleHelp, CircleX, Search, ShieldAlert } from 'lucide-react'
import { formatDate, formatRange } from '../../lib/format'
import { AppLink } from '../../lib/links'
import { Button, Card, Container, Eyebrow } from '../../components/ui'

const LONG = { day: 'numeric', month: 'long', year: 'numeric' }

function Problem({ icon: Icon, tone, title, children }) {
  return (
    <Card className={`flex gap-4 p-6 ring-1 ${tone === 'amber' ? 'ring-amber-200' : 'ring-red-200'}`}>
      <Icon className={`size-7 shrink-0 ${tone === 'amber' ? 'text-amber-600' : 'text-red-600'}`} aria-hidden />
      <div><p className="text-lg font-bold">{title}</p><p className="mt-1 text-stone-600">{children}</p></div>
    </Card>
  )
}

const MAIL = <a href="mailto:info@eltanigeria.org" className="font-semibold underline">info@eltanigeria.org</a>

/* Public: is an ELTAN conference certificate genuine? */
export default function Verify({ result }) {
  const [code, setCode] = useState('')
  return (
    <>
      <Head title="Verify a conference certificate" />
      <section className="border-b border-line bg-white">
        <Container size="md" className="py-10 sm:py-14">
          <Eyebrow className="mb-3">Verification · Certificate of Participation</Eyebrow>
          <h1 className="text-3xl font-extrabold tracking-tight sm:text-4xl">Checking certificate <span className="font-mono">{result.id}</span></h1>
          <form className="mt-6 flex max-w-lg gap-2" onSubmit={(e) => { e.preventDefault(); if (code.trim()) router.get(`/verify-conference-certificate/${encodeURIComponent(code.trim().toUpperCase())}/`) }}>
            <label htmlFor="cert-code" className="sr-only">Another certificate ID</label>
            <input id="cert-code" value={code} onChange={(e) => setCode(e.target.value)} placeholder="Check another ID"
              className="min-w-0 flex-1 rounded-full border-0 px-5 py-3 font-mono uppercase ring-1 ring-stone-300 focus:ring-2 focus:ring-brand-500 focus:outline-none" />
            <Button type="submit"><Search className="size-4" aria-hidden />Verify</Button>
          </form>
        </Container>
      </section>
      <Container size="md" className="py-10">
        {result.state === 'valid' ? (
          <Card className="overflow-hidden">
            <div className="flex items-center gap-3 bg-emerald-600 px-6 py-4 text-white"><BadgeCheck className="size-6" aria-hidden /><p className="text-lg font-bold">Genuine certificate · Issued by ELTAN</p></div>
            <div className="p-6">
              <div className="flex items-center gap-4">
                <span className="grid size-14 shrink-0 place-items-center rounded-full bg-[radial-gradient(circle_at_30%_25%,#f5a04a_0%,#e67918_45%,#b45309_100%)] text-white"><Award className="size-6" aria-hidden /></span>
                <div><p className="font-bold">{result.conference}</p><p className="text-sm text-stone-500">Certificate of Participation</p></div>
              </div>
              <dl className="mt-6 grid gap-4 text-sm sm:grid-cols-2">
                <div><dt className="text-stone-500">Issued to</dt><dd className="text-base font-bold">{result.name}</dd></div>
                <div><dt className="text-stone-500">Certificate ID</dt><dd className="font-mono font-semibold">{result.id}</dd></div>
                <div><dt className="text-stone-500">Conference</dt><dd className="font-semibold"><AppLink href={result.url} className="hover:underline">{result.conference}</AppLink></dd></div>
                <div><dt className="text-stone-500">Held</dt><dd className="font-semibold">{formatRange(result.start, result.end)}</dd></div>
                <div><dt className="text-stone-500">Venue</dt><dd className="font-semibold">{result.venue}</dd></div>
                <div><dt className="text-stone-500">Issued on</dt><dd className="font-semibold">{formatDate(result.issuedAt, LONG)}</dd></div>
              </dl>
            </div>
          </Card>
        ) : result.state === 'revoked' ? (
          <Problem icon={ShieldAlert} tone="amber" title="Certificate withdrawn">This certificate was issued but has since been withdrawn by ELTAN, so it is no longer valid. Contact {MAIL} for more information.</Problem>
        ) : result.state === 'unconfirmed' ? (
          <Problem icon={CircleHelp} tone="amber" title="Cannot be confirmed">The registration behind this certificate is not confirmed. Please contact {MAIL} to resolve this.</Problem>
        ) : (
          <Problem icon={CircleX} tone="red" title="No such certificate">ELTAN has not issued a certificate with this ID. Check it was typed exactly as printed. If it was, the document may not be genuine. Please let us know at {MAIL}.</Problem>
        )}
      </Container>
    </>
  )
}
