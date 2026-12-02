import { Head } from '@inertiajs/react'
import { BadgeCheck, CircleAlert, CircleX, Info } from 'lucide-react'
import { formatDate } from '../../lib/format'
import { Card, Container, Eyebrow } from '../../components/ui'

const LONG = { day: 'numeric', month: 'long', year: 'numeric' }
const MAIL = <a href="mailto:info@eltanigeria.org" className="font-semibold underline">info@eltanigeria.org</a>

function Notice({ icon: Icon, tone, title, children }) {
  const ring = { amber: 'ring-amber-200 text-amber-600', red: 'ring-red-200 text-red-600', sky: 'ring-sky-200 text-sky-600' }[tone]
  return (
    <Card className={`flex gap-4 p-6 ring-1 ${ring}`}>
      <Icon className="size-7 shrink-0" aria-hidden />
      <div className="text-ink"><p className="text-lg font-bold">{title}</p><p className="mt-1 text-stone-600">{children}</p></div>
    </Card>
  )
}

/* Public: the page a membership certificate's QR code opens. */
export default function VerifyCertificate({ result }) {
  return (
    <>
      <Head title="Verify a membership certificate" />
      <section className="border-b border-line bg-white">
        <Container size="md" className="py-10 sm:py-14">
          <Eyebrow className="mb-3">Verification · Membership certificate</Eyebrow>
          <h1 className="text-3xl font-extrabold tracking-tight sm:text-4xl">Certificate status</h1>
        </Container>
      </section>
      <Container size="md" className="py-10">
        {result.state === 'valid' || result.state === 'unpaid' ? (
          <Card className="overflow-hidden">
            <div className={`flex items-center gap-3 px-6 py-4 text-white ${result.state === 'valid' ? 'bg-emerald-600' : 'bg-amber-600'}`}>
              {result.state === 'valid' ? <BadgeCheck className="size-6" aria-hidden /> : <CircleAlert className="size-6" aria-hidden />}
              <p className="text-lg font-bold">{result.state === 'valid' ? 'Genuine certificate · ELTAN member' : 'Membership payment not confirmed'}</p>
            </div>
            <dl className="grid gap-4 p-6 text-sm sm:grid-cols-2">
              <div><dt className="text-stone-500">Member</dt><dd className="text-base font-bold">{result.name}</dd></div>
              {result.eltanNumber && <div><dt className="text-stone-500">ELTAN number</dt><dd className="font-mono font-semibold">{result.eltanNumber}</dd></div>}
              {result.year && <div><dt className="text-stone-500">Membership year</dt><dd className="font-semibold">{result.year}</dd></div>}
              {result.start && <div><dt className="text-stone-500">Valid</dt><dd className="font-semibold">{formatDate(result.start, LONG)} – {formatDate(result.end, LONG)}</dd></div>}
              {result.issuedAt && <div><dt className="text-stone-500">Certificate issued</dt><dd className="font-semibold">{formatDate(result.issuedAt, LONG)}</dd></div>}
            </dl>
            {result.state === 'unpaid' && <p className="border-t border-line px-6 py-4 text-sm text-stone-600">This membership exists, but its payment has not been confirmed, so the certificate should not be relied on. Contact {MAIL} to check.</p>}
          </Card>
        ) : result.state === 'legacy' ? (
          <Notice icon={Info} tone="sky" title="Verified certificate">This link comes from an older ELTAN membership certificate. For more information, contact {MAIL}.</Notice>
        ) : (
          <Notice icon={CircleX} tone="red" title="No such certificate">ELTAN has no membership certificate behind this link. If you were given it as proof of membership, please let us know at {MAIL}.</Notice>
        )}
      </Container>
    </>
  )
}
