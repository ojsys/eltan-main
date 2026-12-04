import { useState } from 'react'
import { Head } from '@inertiajs/react'
import { ArrowRight, BadgeCheck, CalendarDays, Clock, Download, ExternalLink, LayoutDashboard, Link2, Share2, UserRound } from 'lucide-react'
import { AppLink } from '../../lib/links'
import { formatDate } from '../../lib/format'
import { Button, ButtonLink, Card, Container, Eyebrow } from '../../components/ui'
import { EventBadge } from '../../components/EventBadge'

const LONG = { day: 'numeric', month: 'long', year: 'numeric' }

/* Public: one badge someone earned at an ELTAN event — the page they share. */
export default function Badge({ badge, award, holder, issuedAt, isHolder, shareUrl, linkedinShareUrl, linkedinAddUrl, downloadUrl, dashboardUrl }) {
  const [copied, setCopied] = useState('')
  const share = async () => {
    const title = award ? `${holder.name} holds the ELTAN ${badge.title}` : `${holder.name} earned the ELTAN ${badge.label} badge`
    if (navigator.share) { try { await navigator.share({ title, url: shareUrl }) } catch { /* cancelled */ } return }
    try { await navigator.clipboard.writeText(shareUrl); setCopied('Link copied'); setTimeout(() => setCopied(''), 2000) } catch { /* ignore */ }
  }

  return (
    <>
      <Head title={award ? `${holder.name}: ${badge.title}` : `${holder.name} earned the ${badge.label} badge`} />
      <section className="relative overflow-hidden border-b border-line bg-[radial-gradient(ellipse_at_top,#fff4e8_0%,#ffffff_60%)]">
        <Container size="md" className="flex flex-col items-center py-12 text-center sm:py-16">
          <EventBadge badge={badge} className="size-48 sm:size-60" />
          <Eyebrow className="mt-8">{award ? (award.professional ? 'ELTAN professional certificate' : 'ELTAN award') : `ELTAN ${badge.kind.toLowerCase()} badge`}</Eyebrow>
          <h1 className="mt-3 max-w-2xl text-3xl font-extrabold tracking-tight text-balance sm:text-4xl">{badge.title}</h1>
          <p className="mt-3 text-lg text-stone-600">
            {award && !award.professional ? 'Presented to' : 'Earned by'}{' '}
            {holder.profileUrl
              ? <AppLink href={holder.profileUrl} className="font-bold text-ink hover:text-brand-700 hover:underline">{holder.name}</AppLink>
              : <strong className="text-ink">{holder.name}</strong>}
          </p>
          {badge.citation && <p className="mt-2 max-w-xl text-stone-600 italic">{badge.citation}</p>}
          {award?.professional && <p className="mt-2 max-w-xl text-stone-600">For attending {badge.webinarCount} ELTAN professional development webinars in {award.year}{badge.cpdHours ? `, ${badge.cpdHours} CPD hours in all` : ''}.</p>}
          {award?.description && <p className="mt-3 max-w-xl text-sm text-stone-500">{award.description}</p>}
          <div className="mt-7 flex flex-wrap justify-center gap-2">
            <Button onClick={share}><Share2 className="size-4" aria-hidden />{copied || 'Share'}</Button>
            <ButtonLink href={linkedinShareUrl} external variant="secondary">Post on LinkedIn <ExternalLink className="size-3.5" aria-hidden /></ButtonLink>
            {downloadUrl && <ButtonLink href={downloadUrl} variant="secondary"><Download className="size-4" aria-hidden />Certificate</ButtonLink>}
            {linkedinAddUrl && <ButtonLink href={linkedinAddUrl} external variant="secondary">Add to LinkedIn profile <ExternalLink className="size-3.5" aria-hidden /></ButtonLink>}
          </div>
        </Container>
      </section>

      <Container size="md" className="py-10">
        <Card className="p-6 sm:p-8">
          <div className="flex items-center gap-2 text-sm font-bold text-emerald-700"><BadgeCheck className="size-5" aria-hidden />{award && !award.professional ? 'Awarded by ELTAN' : 'Issued by ELTAN after attendance was recorded'}</div>
          <dl className="mt-6 grid gap-5 text-sm sm:grid-cols-2">
            <Fact icon={UserRound} label="Earned by" value={holder.name} />
            <Fact icon={CalendarDays} label={award ? 'Awarded' : 'Held'} value={formatDate(award ? issuedAt : badge.held, LONG)} />
            {badge.cpdHours && <Fact icon={Clock} label="CPD hours" value={`${badge.cpdHours} hour${badge.cpdHours === 1 ? '' : 's'}`} />}
            <Fact icon={Link2} label="Certificate" value={<AppLink href={badge.verifyUrl} className="font-mono text-brand-700 hover:underline">{badge.id}</AppLink>} />
          </dl>
          <p className="mt-6 text-xs text-stone-500">Issued {formatDate(issuedAt, LONG)}. The certificate ID above opens its verification page.</p>
        </Card>

        {isHolder ? (
          <p className="mt-6 text-center text-sm text-stone-500">
            This badge is on your <AppLink href={dashboardUrl} className="font-semibold text-brand-700 hover:underline"><LayoutDashboard className="mr-1 inline size-3.5" aria-hidden />dashboard</AppLink> and your eProfile.
          </p>
        ) : (
          <Card className="mt-6 flex flex-col items-start gap-4 bg-brand-50 p-6 ring-1 ring-brand-200 sm:flex-row sm:items-center">
            <div className="flex-1">
              <p className="font-bold">ELTAN runs a webinar every month</p>
              <p className="mt-1 text-sm text-stone-600">{award?.professional
                ? 'Teachers who attend nine in a year earn the Yearly Professional Certificate, with a badge and CPD hours for every session.'
                : 'English language teachers who attend earn a badge like this one and CPD hours for their record.'}</p>
            </div>
            <ButtonLink href="/events/" variant="secondary">See upcoming events<ArrowRight className="size-4" aria-hidden /></ButtonLink>
          </Card>
        )}
      </Container>
    </>
  )
}

function Fact({ icon: Icon, label, value }) {
  return (
    <div className="flex gap-3">
      <span className="grid size-9 shrink-0 place-items-center rounded-xl bg-stone-100 text-stone-500"><Icon className="size-4" aria-hidden /></span>
      <div><dt className="text-stone-500">{label}</dt><dd className="font-semibold">{value}</dd></div>
    </div>
  )
}
