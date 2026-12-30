import { Head, usePage } from '@inertiajs/react'
import {
  ArrowRight, Award, BadgeCheck, Bell, BookOpen, CalendarDays, CalendarCheck, CircleAlert, ClipboardCheck,
  Download, ExternalLink, FileText, Hourglass, IdCard, Library, MessageCircle, Newspaper, RefreshCw,
  Share2, ShieldCheck, Ticket, Trophy, TriangleAlert, UserRoundPen, UsersRound, Medal, CircleUserRound,
} from 'lucide-react'
import { AppLink } from '../../lib/links'
import { formatDate } from '../../lib/format'
import { Badge, ButtonLink, Card, Container, cx } from '../../components/ui'
import { formatMoment, timeLeft } from '../../lib/categories'
import { EventBadge, WebinarYear } from '../../components/EventBadge'

/* ---- pieces ------------------------------------------------------------ */

function Notice({ tone = 'brand', icon: Icon, title, children, action }) {
  const tones = {
    brand: 'bg-brand-50 ring-brand-200 text-brand-900 [&_svg.lead]:text-brand-600',
    success: 'bg-emerald-50 ring-emerald-200 text-emerald-950 [&_svg.lead]:text-emerald-600',
    warning: 'bg-amber-50 ring-amber-200 text-amber-950 [&_svg.lead]:text-amber-600',
    danger: 'bg-red-50 ring-red-200 text-red-950 [&_svg.lead]:text-red-600',
  }
  return (
    <div className={cx('flex flex-col gap-4 rounded-2xl p-4 ring-1 ring-inset sm:flex-row sm:items-center sm:p-5', tones[tone])}>
      <span className="lead-wrap grid size-10 shrink-0 place-items-center rounded-xl bg-white/80"><Icon className="lead size-5" aria-hidden /></span>
      <div className="min-w-0 flex-1">
        <p className="font-bold">{title}</p>
        {children && <div className="mt-0.5 text-sm leading-relaxed opacity-90">{children}</div>}
      </div>
      {action}
    </div>
  )
}

function Panel({ title, icon: Icon, action, children, className }) {
  return (
    <Card className={cx('p-5 sm:p-6', className)}>
      <div className="mb-4 flex items-center justify-between gap-3">
        <h2 className="flex items-center gap-2 font-bold">{Icon && <Icon className="size-4.5 text-brand-500" aria-hidden />}{title}</h2>
        {action}
      </div>
      {children}
    </Card>
  )
}

function PanelLink({ href, children }) {
  return <AppLink href={href} className="text-sm font-semibold text-brand-700 hover:underline">{children}</AppLink>
}

function Empty({ icon: Icon, children }) {
  return (
    <p className="flex items-center gap-2.5 rounded-xl bg-stone-50 px-3.5 py-3 text-sm text-stone-500">
      <Icon className="size-4 shrink-0" aria-hidden />{children}
    </p>
  )
}

function Ring({ value, size = 112, children }) {
  const r = (size - 12) / 2
  const c = 2 * Math.PI * r
  return (
    <div className="relative grid shrink-0 place-items-center" style={{ width: size, height: size }}>
      <svg width={size} height={size} className="-rotate-90" aria-hidden>
        <circle cx={size / 2} cy={size / 2} r={r} fill="none" stroke="rgb(255 255 255 / 0.15)" strokeWidth="8" />
        <circle cx={size / 2} cy={size / 2} r={r} fill="none" stroke="currentColor" strokeWidth="8" strokeLinecap="round"
          strokeDasharray={c} strokeDashoffset={c * (1 - value / 100)} className="text-brand-300 transition-[stroke-dashoffset] duration-1000" />
      </svg>
      <div className="absolute inset-0 grid place-items-center text-center">{children}</div>
    </div>
  )
}

const VERIFY = {
  approved: [ShieldCheck, 'Verified'],
  pending: [Hourglass, 'Verification pending'],
  rejected: [CircleAlert, 'Not verified'],
}

function MembershipCard({ membership, member }) {
  const [Icon, label] = VERIFY[membership.verification] || VERIFY.pending
  const daysLeft = membership.daysLeft ?? 0
  return (
    <div className="relative overflow-hidden rounded-[1.75rem] bg-gradient-to-br from-[#2a1a0c] via-night to-night p-6 text-white shadow-[var(--shadow-lift)] sm:p-8">
      <div aria-hidden className="absolute -top-24 -right-16 size-72 rounded-full bg-brand-500/35 blur-3xl" />
      <div aria-hidden className="absolute -bottom-28 left-10 size-64 rounded-full bg-brand-700/25 blur-3xl" />
      <div className="relative flex flex-col gap-8 sm:flex-row sm:items-center sm:justify-between">
        <div className="min-w-0">
          <div className="flex flex-wrap items-center gap-2">
            <span className="rounded-full bg-white/10 px-3 py-1 text-xs font-bold tracking-wider uppercase ring-1 ring-white/15">ELTAN {membership.year}</span>
            <span className={cx('inline-flex items-center gap-1 rounded-full px-2.5 py-1 text-xs font-semibold',
              membership.verification === 'approved' ? 'bg-emerald-400/15 text-emerald-200' : membership.verification === 'rejected' ? 'bg-red-400/15 text-red-200' : 'bg-amber-400/15 text-amber-100')}>
              <Icon className="size-3.5" aria-hidden />{label}
            </span>
          </div>
          <p className="mt-5 text-sm text-stone-400">Membership</p>
          <p className="text-2xl font-extrabold tracking-tight">{membership.type}</p>
          <dl className="mt-6 grid grid-cols-2 gap-x-8 gap-y-4 text-sm sm:grid-cols-3">
            <div><dt className="text-stone-400">ELTAN number</dt><dd className="mt-0.5 font-mono text-base font-semibold tracking-wide">{member.eltanNumber || '—'}</dd></div>
            <div><dt className="text-stone-400">Valid until</dt><dd className="mt-0.5 font-semibold">{formatDate(membership.end)}</dd></div>
            <div><dt className="text-stone-400">State chapter</dt><dd className="mt-0.5 font-semibold">{membership.chapter || '—'}</dd></div>
          </dl>
        </div>
        <Ring value={100 - membership.progress}>
          <div>
            <p className="text-3xl leading-none font-extrabold">{daysLeft}</p>
            <p className="mt-1 text-[0.68rem] font-semibold tracking-wide text-stone-400 uppercase">days left</p>
          </div>
        </Ring>
      </div>
    </div>
  )
}

function NoMembership({ latest, links }) {
  if (latest && latest.paymentStatus === 'pending') {
    return (
      <Card className="p-6 sm:p-8">
        <div className="flex items-start gap-4">
          <span className="grid size-12 shrink-0 place-items-center rounded-2xl bg-amber-50 text-amber-600"><Hourglass className="size-6" aria-hidden /></span>
          <div className="min-w-0">
            <Badge tone="neutral">Application in progress</Badge>
            <h2 className="mt-2 text-xl font-extrabold tracking-tight">We’re processing your membership</h2>
            <p className="mt-2 leading-relaxed text-stone-600">
              The ELTAN registration team is reviewing your application and payment. You’ll get an email once your account is
              activated. This usually takes 1–3 business days.
            </p>
            <dl className="mt-5 grid grid-cols-2 gap-4 text-sm sm:grid-cols-4">
              <div><dt className="text-stone-500">Membership</dt><dd className="font-semibold">{latest.type}</dd></div>
              <div><dt className="text-stone-500">Year</dt><dd className="font-semibold">{latest.year || '—'}</dd></div>
              <div><dt className="text-stone-500">State chapter</dt><dd className="font-semibold">{latest.chapter || '—'}</dd></div>
              <div><dt className="text-stone-500">Payment</dt><dd className="font-semibold text-amber-700">Awaiting confirmation</dd></div>
            </dl>
            <ButtonLink href={links.profileUpdate} variant="secondary" size="sm" className="mt-6"><UserRoundPen className="size-4" aria-hidden />Complete your profile</ButtonLink>
          </div>
        </div>
      </Card>
    )
  }
  return (
    <div className="relative overflow-hidden rounded-[1.75rem] bg-gradient-to-br from-brand-500 to-brand-700 p-7 text-white sm:p-9">
      <div aria-hidden className="absolute -top-20 -right-20 size-64 rounded-full bg-white/10 blur-2xl" />
      <IdCard className="relative size-9 text-brand-100" aria-hidden />
      <h2 className="relative mt-4 text-2xl font-extrabold tracking-tight">Become an ELTAN member</h2>
      <p className="relative mt-2 max-w-lg text-brand-50">Unlock member rates at events, the resource library, CPD certificates and your membership certificate.</p>
      <ButtonLink href={links.subscribe} variant="white" className="relative mt-6">View membership plans <ArrowRight className="size-4" aria-hidden /></ButtonLink>
    </div>
  )
}

function Stat({ icon: Icon, value, label }) {
  return (
    <Card className="flex items-center gap-4 p-5">
      <span className="grid size-11 shrink-0 place-items-center rounded-2xl bg-brand-50 text-brand-600"><Icon className="size-5" aria-hidden /></span>
      <div>
        <p className="text-2xl leading-none font-extrabold tabular-nums">{value}</p>
        <p className="mt-1 text-sm text-stone-500">{label}</p>
      </div>
    </Card>
  )
}

function Action({ href, icon: Icon, title, body, badge }) {
  return (
    <AppLink href={href}
      className="group relative flex items-start gap-3.5 rounded-2xl bg-white p-4 shadow-[var(--shadow-card)] transition hover:-translate-y-0.5 hover:shadow-[var(--shadow-lift)]">
      <span className="grid size-10 shrink-0 place-items-center rounded-xl bg-stone-100 text-stone-700 transition group-hover:bg-brand-500 group-hover:text-white"><Icon className="size-5" aria-hidden /></span>
      <span className="min-w-0">
        <span className="flex items-center gap-2 font-bold">{title}{badge}</span>
        <span className="mt-0.5 block text-sm leading-snug text-stone-500">{body}</span>
      </span>
    </AppLink>
  )
}

/* ---- page -------------------------------------------------------------- */

export default function Dashboard({
  member, today, membership, latest, stats, conferenceCertificates, activitiesDue, badges, lockedBadges, webinarProgress, awards, professional, registrations,
  upcoming, news, sigs, links,
}) {
  const { auth } = usePage().props
  const unread = auth.user?.unread || 0
  const hour = new Date().getHours()
  const greeting = hour < 12 ? 'Good morning' : hour < 17 ? 'Good afternoon' : 'Good evening'
  const verification = latest && latest.paymentStatus === 'paid' ? latest.verification : null

  return (
    <>
      <Head title="Dashboard" />

      {/* ---- greeting ---- */}
      <section className="border-b border-line bg-white">
        <Container className="flex flex-col gap-6 py-8 sm:flex-row sm:items-center sm:justify-between sm:py-10">
          <div className="flex items-center gap-4">
            {member.photo
              ? <img src={member.photo} alt="" className="size-16 rounded-2xl object-cover ring-4 ring-brand-50" />
              : <span className="grid size-16 place-items-center rounded-2xl bg-gradient-to-br from-brand-400 to-brand-600 text-xl font-extrabold text-white">{auth.user?.initials}</span>}
            <div>
              <p className="text-sm font-medium text-stone-500">{formatDate(today, { weekday: 'long', day: 'numeric', month: 'long' })}</p>
              <h1 className="text-2xl font-extrabold tracking-tight sm:text-3xl">{greeting}, {member.firstName || 'member'}</h1>
            </div>
          </div>
          <div className="flex flex-wrap gap-2">
            <ButtonLink href={links.eprofile} variant="secondary" size="sm"><CircleUserRound className="size-4" aria-hidden />My eProfile</ButtonLink>
            {unread > 0 && (
              <ButtonLink href="/members/notifications/" variant="secondary" size="sm">
                <Bell className="size-4" aria-hidden />{unread} new
              </ButtonLink>
            )}
            <ButtonLink href={links.events} size="sm"><CalendarDays className="size-4" aria-hidden />Find events</ButtonLink>
          </div>
        </Container>
      </section>

      <Container className="py-8 sm:py-10">
        {/* ---- things to act on ---- */}
        <div className="mb-8 space-y-3 empty:hidden">
          {conferenceCertificates.ready.length > 0 && (
            <Notice tone="success" icon={Award}
              title={`Your Certificate of Participation ${conferenceCertificates.ready.length > 1 ? 'are' : 'is'} ready`}
              action={<div className="flex flex-wrap gap-2">{conferenceCertificates.ready.map((c) => (
                <ButtonLink key={c.url} href={c.url} size="sm"><Download className="size-4" aria-hidden />{c.title}</ButtonLink>
              ))}</div>}>
              Download your certificate for the conference{conferenceCertificates.ready.length > 1 ? 's' : ''} you attended.
            </Notice>
          )}
          {!conferenceCertificates.ready.length && conferenceCertificates.pending.length > 0 && (
            <Notice icon={Hourglass} title="Your Certificate of Participation is not ready yet">
              Certificates for {conferenceCertificates.pending.map((c) => c.title).join(', ')} are released after the conference
              has ended. Yours will appear right here, ready to download, as soon as they are.
            </Notice>
          )}
          {activitiesDue.map((a) => (
            <Notice key={a.url} icon={ClipboardCheck} title={a.earns ? `Get your certificate for ${a.title}` : `How was ${a.title}?`}
              action={<ButtonLink href={a.url} size="sm">{a.earns ? 'Complete it now' : 'Give feedback'} <ArrowRight className="size-4" aria-hidden /></ButtonLink>}>
              Complete the short {a.name.toLowerCase()}.{a.needsCode && ' You’ll need the attendance code announced during the session.'}
              {a.closesAt && <> <strong>{timeLeft(a.closesAt)} left</strong>: it closes on {formatMoment(a.closesAt)}{a.earns && ', and the certificate and badge can’t be earned after that'}.</>}
            </Notice>
          ))}
          {verification === 'pending' && (
            <Notice tone="warning" icon={Hourglass} title="Qualification certificate under review">
              Your payment has been received. Your membership will be fully activated and your certificate available to download
              once our team verifies your qualification document. We’ll email you when it’s done.
            </Notice>
          )}
          {verification === 'rejected' && (
            <Notice tone="danger" icon={CircleAlert} title="Qualification certificate not approved">
              Your submitted qualification document could not be verified. Please contact our support team to resubmit the correct documentation.
            </Notice>
          )}
          {membership && membership.daysLeft <= 30 && (
            <Notice tone="warning" icon={TriangleAlert} title={`Membership expires in ${membership.daysLeft} day${membership.daysLeft === 1 ? '' : 's'}`}
              action={<ButtonLink href={links.subscribe} size="sm"><RefreshCw className="size-4" aria-hidden />Renew</ButtonLink>}>
              Renew now to keep access to all ELTAN benefits without interruption.
            </Notice>
          )}
        </div>

        <div className="grid gap-8 lg:grid-cols-[minmax(0,1fr)_22rem]">
          {/* ---- main column ---- */}
          <div className="min-w-0 space-y-8">
            {membership ? <MembershipCard membership={membership} member={member} /> : <NoMembership latest={latest} links={links} />}

            <div className="grid grid-cols-2 gap-4 xl:grid-cols-4">
              <Stat icon={CalendarCheck} value={stats.events_attended} label="Events attended" />
              <Stat icon={Download} value={stats.resources_downloaded} label="Downloads" />
              <Stat icon={Award} value={stats.certificates_earned} label="Certificates" />
              <Stat icon={UsersRound} value={stats.sigs} label="SIGs joined" />
            </div>

            <section>
              <h2 className="mb-4 text-lg font-bold">Quick actions</h2>
              <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
                <Action href={links.subscribe} icon={RefreshCw} title="Renew membership" body="Extend your membership for another year" />
                <Action href={links.certificates} icon={BadgeCheck} title="My certificates" body="Download your membership certificates" />
                <Action href={links.conferences} icon={Ticket} title="My conferences" body="Tickets and certificates of participation" />
                <Action href={links.eprofile} icon={CircleUserRound} title="My eProfile" body="Your profile, connections and posts"
                  badge={unread > 0 ? <span className="rounded-full bg-red-600 px-1.5 text-[0.65rem] leading-4 font-bold text-white">{unread}</span> : null} />
                <Action href={links.portfolio} icon={Medal} title="CPD portfolio" body="Your CPD record, achievements and reports" />
                <Action href={links.resources} icon={Library} title="Resources" body="Teaching materials and journals" />
                <Action href={links.profileUpdate} icon={UserRoundPen} title="Update details" body="Keep your contact details current" />
              </div>
            </section>

            {(awards.length > 0 || professional) && (
              <Panel title="Professional certificate and awards" icon={Trophy}>
                {professional && !professional.earned && (
                  <div className="mb-5 flex items-center gap-4 rounded-2xl bg-[linear-gradient(120deg,#fffbeb,#fef3c7)] p-4 ring-1 ring-amber-200">
                    <EventBadge title="" className={cx('size-16', 'opacity-60 grayscale-[0.6]')}
                      badge={{ id: 'pro-preview', colour: 'gold', kindSlug: 'professional', label: 'Professional', ribbon: String(professional.year) }} />
                    <div className="min-w-0 flex-1">
                      <p className="font-bold">Yearly Professional Certificate {professional.year}</p>
                      <p className="text-sm text-amber-900/80">
                        {!professional.member ? `The yearly certificate is for ELTAN members. You have ${professional.count} of the ${professional.required} webinar badges it needs, and they count when you join.`
                          : professional.count >= professional.required ? 'You have the badges for it. It is on its way.'
                          : `Earn ${professional.required - professional.count} more webinar badge${professional.required - professional.count === 1 ? '' : 's'} this year to receive it.`}
                      </p>
                      <div className="mt-2 flex items-center gap-3">
                        <div className="h-2 flex-1 overflow-hidden rounded-full bg-white ring-1 ring-amber-200" role="progressbar"
                          aria-valuemin={0} aria-valuemax={professional.required} aria-valuenow={professional.count}
                          aria-label="Webinar badges towards the yearly certificate">
                          <div className="h-full rounded-full bg-[linear-gradient(90deg,#e0a82e,#b8860b)]" style={{ width: `${(professional.count / professional.required) * 100}%` }} />
                        </div>
                        <span className="text-sm font-bold text-amber-900">{professional.count}/{professional.required}</span>
                      </div>
                    </div>
                  </div>
                )}
                {awards.length > 0 && (
                  <ul className="grid gap-4 sm:grid-cols-2">
                    {awards.map((a) => (
                      <li key={a.id} className="rounded-2xl bg-[linear-gradient(160deg,#fffdf5,#ffffff)] p-4 ring-1 ring-amber-200">
                        <div className="flex items-center gap-4">
                          <AppLink href={a.url} className="shrink-0 transition hover:scale-105"><EventBadge badge={a} className="size-20" /></AppLink>
                          <div className="min-w-0">
                            <AppLink href={a.url} className="font-bold leading-snug hover:text-brand-700">{a.title}</AppLink>
                            <p className="text-sm text-stone-500">
                              {a.kindSlug === 'professional' ? `${a.webinarCount} webinars${a.cpdHours ? ` · ${a.cpdHours} CPD hours` : ''}` : (a.citation || a.kind)}
                            </p>
                          </div>
                        </div>
                        <div className="mt-4 flex flex-wrap gap-2">
                          <ButtonLink href={a.downloadUrl} size="sm"><Download className="size-4" aria-hidden />Certificate</ButtonLink>
                          <ButtonLink href={a.linkedinUrl} size="sm" variant="secondary" external>Add to LinkedIn <ExternalLink className="size-3.5" aria-hidden /></ButtonLink>
                          <ButtonLink href={a.url} size="sm" variant="ghost"><Share2 className="size-4" aria-hidden />Share</ButtonLink>
                        </div>
                      </li>
                    ))}
                  </ul>
                )}
              </Panel>
            )}

            {(badges.length > 0 || lockedBadges > 0 || registrations.length > 0 || webinarProgress) && (
              <Panel title="My badges and events" icon={Medal} action={<PanelLink href={links.events}>Find events</PanelLink>}>
                {webinarProgress && <WebinarYear progress={webinarProgress} className="mb-5 rounded-2xl bg-stone-50 p-4" />}
                {lockedBadges > 0 && (
                  <Notice tone="brand" icon={Medal} title={`${lockedBadges} badge${lockedBadges === 1 ? ' is' : 's are'} waiting for you`}
                    action={<ButtonLink href={links.subscribe} size="sm">{membership || latest ? 'Renew membership' : 'Become a member'}</ButtonLink>}>
                    Badges are shown on the dashboard and eProfile for ELTAN members. Your attendance is kept: they appear the moment your membership is confirmed. Your certificates are below.
                  </Notice>
                )}
                {badges.length > 0 ? (
                  <ul className="grid gap-4 sm:grid-cols-2">
                    {badges.map((b) => (
                      <li key={b.id} className="rounded-2xl p-4 ring-1 ring-line">
                        <div className="flex items-center gap-4">
                          <AppLink href={b.url} className="shrink-0 transition hover:scale-105"><EventBadge badge={b} className="size-20" /></AppLink>
                          <div className="min-w-0">
                            <AppLink href={b.url} className="font-bold leading-snug hover:text-brand-700">{b.title}</AppLink>
                            <p className="text-sm text-stone-500">{b.kind} · {formatDate(b.held, { month: 'long', year: 'numeric' })}{b.cpdHours ? ` · ${b.cpdHours} CPD hour${b.cpdHours === 1 ? '' : 's'}` : ''}</p>
                          </div>
                        </div>
                        <div className="mt-4 flex flex-wrap gap-2">
                          <ButtonLink href={b.downloadUrl} size="sm"><Download className="size-4" aria-hidden />Certificate</ButtonLink>
                          <ButtonLink href={b.linkedinUrl} size="sm" variant="secondary" external>Add to LinkedIn <ExternalLink className="size-3.5" aria-hidden /></ButtonLink>
                          <ButtonLink href={b.url} size="sm" variant="ghost"><Share2 className="size-4" aria-hidden />Share badge</ButtonLink>
                        </div>
                      </li>
                    ))}
                  </ul>
                ) : webinarProgress && !lockedBadges && (
                  <p className="text-sm text-stone-500">Attend an ELTAN webinar and complete its short survey within 48 hours to earn your first badge. Badges appear here and on your eProfile.</p>
                )}
                {registrations.length > 0 && (
                  <ul className={cx('divide-y divide-line', (badges.length > 0 || lockedBadges > 0) && 'mt-4')}>
                    {registrations.map((r) => (
                      <li key={r.url} className="flex items-center gap-3 py-3">
                        <span className="grid size-10 shrink-0 place-items-center rounded-xl bg-brand-50 text-brand-600"><Ticket className="size-4.5" aria-hidden /></span>
                        <div className="min-w-0 flex-1">
                          <AppLink href={r.url} className="block truncate font-semibold hover:text-brand-700">{r.title}</AppLink>
                          <p className="text-sm text-stone-500">{formatDate(r.date)}{r.ticket && <> · Ticket <span className="font-mono">{r.ticket}</span></>}</p>
                        </div>
                        {r.certificateUrl && <ButtonLink href={r.certificateUrl} size="sm" variant="secondary"><Download className="size-4" aria-hidden />Certificate</ButtonLink>}
                        {!r.certificateUrl && r.activity === 'done' && <Badge tone="live">Activity done</Badge>}
                        {r.activity === 'open' && <Badge>Activity open</Badge>}
                      </li>
                    ))}
                  </ul>
                )}
              </Panel>
            )}
          </div>

          {/* ---- side column ---- */}
          <aside className="min-w-0 space-y-6">
            <Panel title="Certificates" icon={Award}>
              <div className="grid gap-2">
                {membership?.canDownloadCertificate ? (
                  <ButtonLink href={links.certificates} className="w-full"><Download className="size-4" aria-hidden />Membership certificate</ButtonLink>
                ) : membership ? (
                  <p className="flex items-center gap-2 rounded-xl bg-amber-50 px-3.5 py-3 text-sm font-medium text-amber-900"><Hourglass className="size-4" aria-hidden />Certificate pending verification</p>
                ) : (
                  <ButtonLink href={links.subscribe} className="w-full">Subscribe for a certificate</ButtonLink>
                )}
                {conferenceCertificates.ready.map((c) => (
                  <ButtonLink key={c.url} href={c.url} variant="secondary" className="w-full"><Award className="size-4 text-emerald-600" aria-hidden />Conference certificate {c.year}</ButtonLink>
                ))}
                {conferenceCertificates.pending.map((c) => (
                  <p key={c.title} title={`Certificates for ${c.title} have not been released yet`}
                    className="flex items-center gap-2 rounded-xl bg-stone-50 px-3.5 py-2.5 text-sm text-stone-500">
                    <Hourglass className="size-4" aria-hidden />Conference certificate {c.year}: not yet released
                  </p>
                ))}
              </div>
            </Panel>

            <Panel title="Upcoming events" icon={CalendarDays} action={<PanelLink href={links.events}>See all</PanelLink>}>
              {upcoming.length ? (
                <ul className="space-y-3">
                  {upcoming.map((e) => {
                    const d = new Date(`${e.date}T00:00:00`)
                    return (
                      <li key={e.url}>
                        <AppLink href={e.url} className="group flex items-center gap-3">
                          <span className="grid w-12 shrink-0 place-items-center rounded-xl bg-brand-50 py-1.5 text-center leading-none">
                            <span className="text-[0.62rem] font-bold text-brand-600 uppercase">{d.toLocaleDateString('en-GB', { month: 'short' })}</span>
                            <span className="text-lg font-extrabold">{d.getDate()}</span>
                          </span>
                          <span className="line-clamp-2 text-sm font-semibold group-hover:text-brand-700">{e.title}</span>
                        </AppLink>
                      </li>
                    )
                  })}
                </ul>
              ) : <Empty icon={CalendarDays}>No upcoming events right now</Empty>}
            </Panel>

            <Panel title="My SIGs" icon={UsersRound} action={<PanelLink href={links.sigs}>Browse</PanelLink>}>
              {sigs.length ? (
                <ul className="space-y-1">
                  {sigs.map((sig) => (
                    <li key={sig.url}>
                      <a href={sig.url} className="flex items-center justify-between gap-3 rounded-xl px-2 py-2 hover:bg-stone-50">
                        <span className="truncate text-sm font-semibold">{sig.title}</span>
                        <span className="shrink-0 text-xs text-stone-500">{sig.members} member{sig.members === 1 ? '' : 's'}</span>
                      </a>
                    </li>
                  ))}
                </ul>
              ) : <Empty icon={UsersRound}>You haven’t joined a SIG yet</Empty>}
            </Panel>

            <Panel title="Latest news" icon={Newspaper} action={<PanelLink href={links.news}>All news</PanelLink>}>
              {news.length ? (
                <ul className="space-y-3">
                  {news.map((n) => (
                    <li key={n.url}>
                      <AppLink href={n.url} className="group block">
                        <span className="line-clamp-2 text-sm font-semibold group-hover:text-brand-700">{n.headline}</span>
                        <span className="text-xs text-stone-500">{formatDate(n.date)}</span>
                      </AppLink>
                    </li>
                  ))}
                </ul>
              ) : <Empty icon={Newspaper}>No recent news</Empty>}
            </Panel>

            <Panel title="Community" icon={BookOpen}>
              <div className="grid gap-2">
                <ButtonLink href={links.whatsapp} external variant="secondary" className="w-full"><MessageCircle className="size-4 text-emerald-600" aria-hidden />WhatsApp community</ButtonLink>
                <a href={links.constitution} className="inline-flex h-11 w-full items-center justify-center gap-2 rounded-full text-[0.95rem] font-semibold text-ink ring-1 ring-line transition hover:bg-stone-50">
                  <FileText className="size-4" aria-hidden />ELTAN constitution
                </a>
              </div>
            </Panel>
          </aside>
        </div>
      </Container>
    </>
  )
}
