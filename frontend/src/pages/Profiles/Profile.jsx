import { useState } from 'react'
import { Head, usePage } from '@inertiajs/react'
import {
  Award, BadgeCheck, Camera, Medal, MessageSquare, BookOpen, Briefcase, ChevronRight, CircleAlert, CirclePlus, Clock, EyeOff, Flag, Globe,
  GraduationCap, Lock, Mail, MapPin, Newspaper, PenLine, Phone, School, Search, Share2, ShieldCheck, Sparkles,
  UserMinus, UserPlus, UserRoundCheck, UsersRound,
} from 'lucide-react'
import { AppLink } from '../../lib/links'
import { formatDate } from '../../lib/format'
import { postForm } from '../../lib/http'
import { Button, ButtonLink, Card, Container, cx } from '../../components/ui'
import Avatar from '../../components/profiles/Avatar'
import { BadgeShelf, EventBadge } from '../../components/EventBadge'
import Lightbox from '../../components/Lightbox'
import PostCard from '../../components/profiles/PostCard'

const CHIP_ICON = { public: Globe, members: UsersRound, private: Lock }

function Chip({ chip }) {
  if (!chip) return null
  const Icon = CHIP_ICON[chip.value] || Globe
  return <span title="Who can see this" className="ml-auto inline-flex items-center gap-1 rounded-full bg-stone-100 px-2.5 py-1 text-xs font-semibold text-stone-600"><Icon className="size-3.5" aria-hidden />{chip.label}</span>
}

function Section({ id, icon: Icon, title, chip, action, children }) {
  return (
    <Card as="section" id={id} className="scroll-mt-24 p-5 sm:p-7">
      <h2 className="mb-5 flex items-center gap-2.5 text-lg font-bold">
        <span className="grid size-9 place-items-center rounded-xl bg-brand-50 text-brand-600"><Icon className="size-4.5" aria-hidden /></span>
        {title}
        {chip ? <Chip chip={chip} /> : action && <span className="ml-auto">{action}</span>}
      </h2>
      {children}
    </Card>
  )
}

function Timeline({ items, icon: Icon, verified }) {
  return (
    <ol className="relative space-y-6 before:absolute before:top-2 before:bottom-2 before:left-[1.1rem] before:w-px before:bg-line">
      {items.map((item, i) => (
        <li key={i} className="relative flex gap-4">
          <span className={cx('z-10 grid size-9 shrink-0 place-items-center rounded-full ring-4 ring-white', verified ? 'bg-emerald-50 text-emerald-600' : 'bg-stone-100 text-stone-500')}>
            <Icon className="size-4" aria-hidden />
          </span>
          <div className="min-w-0 pt-1">{item}</div>
        </li>
      ))}
    </ol>
  )
}

function Relation({ relation, profile, connectionId }) {
  const here = typeof window !== 'undefined' ? window.location.pathname : profile.url
  const { auth } = usePage().props
  if (!auth.user) return <ButtonLink href={`/accounts/login/?next=${encodeURIComponent(here)}`}><UserPlus className="size-4" aria-hidden />Sign in to connect</ButtonLink>
  if (relation === 'connected') {
    return (
      <>
        <span className="inline-flex h-11 items-center gap-2 rounded-full bg-emerald-50 px-5 font-semibold text-emerald-800"><UserRoundCheck className="size-4" aria-hidden />Connected</span>
        <Button variant="ghost" aria-label="Remove connection" onClick={() => window.confirm('Remove this connection?') && postForm(`/members/${profile.username}/disconnect/`, { next: here })}>
          <UserMinus className="size-4" aria-hidden />
        </Button>
      </>
    )
  }
  if (!auth.user.isMember) return <ButtonLink href="/subscribe/" variant="secondary"><UserPlus className="size-4" aria-hidden />Members can connect · Subscribe</ButtonLink>
  if (relation === 'sent') return <Button variant="secondary" onClick={() => postForm(`/members/${profile.username}/disconnect/`, { next: here })}><Clock className="size-4" aria-hidden />Request sent · withdraw</Button>
  if (relation === 'received') return <Button onClick={() => postForm(`/members/connections/${connectionId}/respond/`, { accept: '1', next: here })}><UserRoundCheck className="size-4" aria-hidden />Accept request</Button>
  return <Button onClick={() => postForm(`/members/${profile.username}/connect/`, { next: here })}><UserPlus className="size-4" aria-hidden />Connect</Button>
}

export default function Profile({
  profile, show, chips, isOwner, isStaffView, relation, connectionId, connectionCount, connections, certificates, badges,
  experiences, qualifications, yearsTeaching, posts: firstPosts, reactionKinds, completeness, missing, canPublish,
  cannotPublishReason, reportUrl, messageUrl,
}) {
  const [posts, setPosts] = useState(firstPosts)
  const [shared, setShared] = useState('')
  const [viewing, setViewing] = useState(-1)
  const editUrl = isOwner ? '/members/me/edit/#sec-photos' : null
  const pictures = [
    profile.photo && { id: 'photo', title: 'Profile photo', full: profile.photo, alt: `${profile.name}’s profile photo`, caption: profile.name, editUrl },
    profile.cover && { id: 'cover', title: 'Cover photo', full: profile.cover, alt: `${profile.name}’s cover photo`, caption: profile.name, editUrl },
  ].filter(Boolean)
  const view = (id) => setViewing(pictures.findIndex((p) => p.id === id))
  const share = async () => {
    if (navigator.share) { try { await navigator.share({ title: `${profile.name} on ELTAN`, url: profile.shareUrl }) } catch { /* cancelled */ } return }
    try { await navigator.clipboard.writeText(profile.shareUrl); setShared('Link copied'); setTimeout(() => setShared(''), 2000) } catch { /* ignore */ }
  }
  const tabs = [
    profile.bio && ['about', 'About'],
    show.certificates && badges.length > 0 && ['badges', 'Badges'],
    show.certificates && ['certificates', 'Certificates'],
    experiences.length && ['experience', 'Experience'],
    qualifications.length && ['qualifications', 'Qualifications'],
    show.updates && ['posts', 'Posts'],
  ].filter(Boolean)

  return (
    <>
      <Head title={`${profile.name}${profile.headline ? ` — ${profile.headline}` : ''}`} />
      <div className="bg-[#f4f2ee]">
        <Container size="lg" className="space-y-4 py-6 sm:py-8">
          {isOwner && profile.suspended && (
            <div className="flex items-center gap-3 rounded-2xl bg-amber-50 p-4 text-amber-950 ring-1 ring-amber-200"><CircleAlert className="size-5 text-amber-600" aria-hidden /><span><strong>Your profile is suspended</strong> and hidden from others. Please contact ELTAN.</span></div>
          )}
          {isOwner && !profile.suspended && !profile.published && (
            <div className="flex flex-col gap-3 rounded-2xl bg-white p-4 shadow-[var(--shadow-card)] ring-1 ring-brand-200 sm:flex-row sm:items-center">
              <EyeOff className="size-5 shrink-0 text-brand-600" aria-hidden />
              <p className="flex-1 text-sm"><strong>Only you can see this page.</strong> {canPublish ? 'Review it, then publish it to appear in eProfiles.' : cannotPublishReason}</p>
              {canPublish
                ? <Button size="sm" onClick={() => postForm('/members/me/publish/', { publish: '1' })}><Globe className="size-4" aria-hidden />Publish my profile</Button>
                : <ButtonLink href="/subscribe/" size="sm">Become a member</ButtonLink>}
            </div>
          )}
          {isStaffView && (
            <div className="rounded-2xl bg-amber-50 p-4 text-sm text-amber-950 ring-1 ring-amber-200">Staff view: this profile is {profile.suspended ? 'suspended' : 'not published'} and hidden from members and visitors.</div>
          )}

          {/* ---- hero ---- */}
          <Card as="header" className="overflow-hidden">
            <div className="relative h-40 bg-cover bg-center sm:h-52" style={{ backgroundImage: 'radial-gradient(120% 160% at 100% 0%, #E67918 0%, rgba(230,121,24,0) 60%), linear-gradient(120deg,#1A1A1A,#7A3D08)' }}>
              {profile.cover && (
                <button type="button" onClick={() => view('cover')} aria-label="View cover photo" className="group block size-full cursor-pointer focus-visible:ring-4 focus-visible:ring-brand-500 focus-visible:outline-none focus-visible:ring-inset">
                  <img src={profile.cover} alt="" className="size-full object-cover transition group-hover:brightness-95" />
                </button>
              )}
              {isOwner && <AppLink href={editUrl} className="absolute top-3 right-3 inline-flex items-center gap-2 rounded-full bg-white/95 px-3.5 py-2 text-sm font-semibold shadow-sm hover:bg-white"><Camera className="size-4" aria-hidden />{profile.cover ? 'Edit cover' : 'Add cover'}</AppLink>}
            </div>
            <div className="px-5 pb-6 sm:px-8">
              <div className="flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
                <div className="relative z-10 -mt-14 size-28 shrink-0 rounded-full sm:-mt-16 sm:size-36">
                  {profile.photo ? (
                    <button type="button" onClick={() => view('photo')} aria-label="View profile photo" className="block size-full cursor-pointer rounded-full transition hover:brightness-95 focus-visible:ring-4 focus-visible:ring-brand-500 focus-visible:outline-none">
                      <Avatar person={profile} size="fill" ring />
                    </button>
                  ) : <Avatar person={profile} size="fill" ring className="text-3xl sm:text-4xl" />}
                  {isOwner && <AppLink href={editUrl} aria-label={profile.photo ? 'Change profile photo' : 'Add a profile photo'} className="absolute right-0 bottom-0 grid size-9 place-items-center rounded-full bg-stone-100 ring-2 ring-white hover:bg-stone-200 sm:right-1.5 sm:bottom-1.5"><Camera className="size-4.5" aria-hidden /></AppLink>}
                </div>
                <div className="flex flex-wrap items-center gap-2">
                  {isOwner ? (
                    <>
                      <ButtonLink href="/members/me/edit/"><PenLine className="size-4" aria-hidden />Edit profile</ButtonLink>
                      {profile.published && <Button variant="secondary" onClick={() => postForm('/members/me/publish/', { publish: '0' })}><EyeOff className="size-4" aria-hidden />Unpublish</Button>}
                    </>
                  ) : <Relation relation={relation} profile={profile} connectionId={connectionId} />}
                  {messageUrl && <ButtonLink href={messageUrl} variant="secondary"><MessageSquare className="size-4" aria-hidden />Message</ButtonLink>}
                  {profile.visible && <Button variant="secondary" onClick={share}><Share2 className="size-4" aria-hidden />{shared || 'Share'}</Button>}
                </div>
              </div>
              <h1 className="mt-4 flex flex-wrap items-center gap-x-3 gap-y-1 text-2xl font-extrabold tracking-tight sm:text-3xl">
                {profile.name}
                {profile.isMember && <span title="Current ELTAN member" className="inline-flex items-center gap-1 rounded-full bg-brand-50 px-2.5 py-1 text-xs font-bold text-brand-800 ring-1 ring-brand-200"><BadgeCheck className="size-3.5" aria-hidden />ELTAN member</span>}
              </h1>
              {profile.headline && <p className="mt-1.5 text-lg text-stone-700">{profile.headline}</p>}
              <ul className="mt-3 flex flex-wrap gap-x-5 gap-y-1.5 text-sm text-stone-500">
                {profile.institution && <li className="flex items-center gap-1.5"><School className="size-4 text-brand-500" aria-hidden />{profile.institution}</li>}
                {profile.state && <li className="flex items-center gap-1.5"><MapPin className="size-4 text-brand-500" aria-hidden />{profile.state}</li>}
              </ul>
              {(show.connections || isOwner || show.certificates || yearsTeaching) && (
                <div className="mt-5 flex flex-wrap gap-2">
                  {(show.connections || isOwner) && <AppLink href={isOwner ? '/members/connections/' : '#sec-connections'} className="rounded-2xl bg-stone-50 px-4 py-2.5 ring-1 ring-line hover:bg-stone-100"><strong className="text-lg">{connectionCount}</strong> <span className="text-sm text-stone-500">connection{connectionCount === 1 ? '' : 's'}</span></AppLink>}
                  {show.certificates && badges.length > 0 && (
                    <a href="#sec-badges" className="flex items-center gap-2.5 rounded-2xl bg-stone-50 py-1.5 pr-4 pl-2 ring-1 ring-line hover:bg-stone-100">
                      <span className="flex -space-x-3">{badges.slice(0, 4).map((b) => <EventBadge key={b.id} badge={b} title="" className="size-9" />)}</span>
                      <span><strong className="text-lg">{badges.length}</strong> <span className="text-sm text-stone-500">badge{badges.length === 1 ? '' : 's'}</span></span>
                    </a>
                  )}
                  {show.certificates && <a href="#sec-certificates" className="rounded-2xl bg-stone-50 px-4 py-2.5 ring-1 ring-line hover:bg-stone-100"><strong className="text-lg">{certificates.length}</strong> <span className="text-sm text-stone-500">ELTAN certificate{certificates.length === 1 ? '' : 's'}</span></a>}
                  {yearsTeaching ? <a href="#sec-experience" className="rounded-2xl bg-stone-50 px-4 py-2.5 ring-1 ring-line hover:bg-stone-100"><strong className="text-lg">{yearsTeaching}+</strong> <span className="text-sm text-stone-500">year{yearsTeaching === 1 ? '' : 's'} teaching</span></a> : null}
                </div>
              )}
            </div>
            {tabs.length > 1 && (
              <nav aria-label="Profile sections" className="flex gap-1 overflow-x-auto overflow-y-hidden border-t border-line px-4 [scrollbar-width:none]">
                {tabs.map(([key, label]) => <a key={key} href={`#sec-${key}`} className="px-3 py-3 text-sm font-semibold whitespace-nowrap text-stone-500 hover:text-ink">{label}</a>)}
              </nav>
            )}
          </Card>

          <div className="grid grid-cols-[minmax(0,1fr)] gap-4 lg:grid-cols-[minmax(0,1fr)_20rem]">
            <main className="min-w-0 space-y-4">
              {profile.bio && (
                <Section id="sec-about" icon={Sparkles} title="About" chip={chips.bio}>
                  <p className="leading-relaxed whitespace-pre-line text-stone-700">{profile.bio}</p>
                </Section>
              )}
              {show.certificates && (badges.length > 0 || isOwner) && (
                <Section id="sec-badges" icon={Medal} title="Badges" chip={chips.certificates}>
                  {badges.length > 0 ? (
                    <>
                      <BadgeShelf badges={badges} />
                      <p className="mt-5 text-xs text-stone-500">Earned by attending ELTAN webinars and events. Each badge links to a page that confirms it.</p>
                    </>
                  ) : (
                    <p className="text-sm text-stone-500">Attend an ELTAN webinar and complete its short activity to earn a badge. Your badges appear here automatically.</p>
                  )}
                </Section>
              )}
              {show.certificates && (
                <Section id="sec-certificates" icon={Award} title="ELTAN certificates" chip={chips.certificates}>
                  {certificates.length ? (
                    <Timeline verified icon={Award} items={certificates.map((c) => (
                      <>
                        <h3 className="flex flex-wrap items-center gap-2 font-bold">
                          {c.url ? <a href={c.url} className="hover:underline">{c.title}</a> : c.title}
                          <span className="inline-flex items-center gap-1 text-xs font-semibold text-emerald-700"><ShieldCheck className="size-3.5" aria-hidden />Verified</span>
                        </h3>
                        <p className="text-sm text-stone-600">{c.description}</p>
                        <p className="mt-0.5 text-xs text-stone-500">
                          {formatDate(c.when, { month: 'long', year: 'numeric' })}{c.hours ? ` · ${c.hours} CPD hour${c.hours === 1 ? '' : 's'}` : ''}
                          {c.verifyUrl && <> · <a href={c.verifyUrl} className="font-semibold text-brand-700 hover:underline">Verify certificate</a></>}
                        </p>
                      </>
                    ))} />
                  ) : <p className="text-sm text-stone-500">{isOwner ? 'Certificates you earn at ELTAN events and conferences appear here automatically.' : 'No ELTAN certificates yet.'}</p>}
                </Section>
              )}
              {experiences.length > 0 && (
                <Section id="sec-experience" icon={Briefcase} title="Experience" chip={chips.experience}>
                  <Timeline icon={Briefcase} items={experiences.map((x) => (
                    <>
                      <h3 className="flex flex-wrap items-center gap-2 font-bold">{x.title}{!x.end && <span className="rounded-full bg-emerald-50 px-2 text-xs font-semibold text-emerald-700">Current</span>}</h3>
                      <p className="text-sm text-stone-600">{x.organization}</p>
                      <p className="text-xs text-stone-500">{x.start} – {x.end || 'now'}</p>
                      {x.description && <p className="mt-2 text-sm leading-relaxed whitespace-pre-line text-stone-600">{x.description}</p>}
                    </>
                  ))} />
                </Section>
              )}
              {qualifications.length > 0 && (
                <Section id="sec-qualifications" icon={GraduationCap} title="Qualifications" chip={chips.qualifications}>
                  <Timeline icon={GraduationCap} items={qualifications.map((q) => (
                    <>
                      <h3 className="font-bold">{q.title}</h3>
                      {q.organization && <p className="text-sm text-stone-600">{q.organization}</p>}
                      {(q.start || q.end) && <p className="text-xs text-stone-500">{q.start ? `${q.start} – ` : ''}{q.end || ''}</p>}
                      {q.description && <p className="mt-2 text-sm leading-relaxed whitespace-pre-line text-stone-600">{q.description}</p>}
                    </>
                  ))} />
                </Section>
              )}
              {show.updates && (
                <section id="sec-posts" className="scroll-mt-24 space-y-4">
                  <div className="flex items-center justify-between px-1">
                    <h2 className="flex items-center gap-2 text-lg font-bold"><Newspaper className="size-5 text-brand-500" aria-hidden />Posts</h2>
                    {isOwner && <ButtonLink href="/members/" size="sm" variant="secondary"><PenLine className="size-4" aria-hidden />Start a post</ButtonLink>}
                  </div>
                  {posts.length
                    ? posts.map((post) => <PostCard key={post.id} post={post} reactionKinds={reactionKinds} onRemoved={(id) => setPosts((list) => list.filter((p) => p.id !== id))} />)
                    : <Card className="p-8 text-center text-stone-500">No posts yet.</Card>}
                </section>
              )}
            </main>

            <aside className="space-y-4">
              {isOwner && completeness !== null && (
                <Card className="p-5">
                  <div className="flex items-center gap-4">
                    <div className="grid size-16 shrink-0 place-items-center rounded-full text-sm font-extrabold"
                      style={{ background: `conic-gradient(#E67918 ${completeness * 3.6}deg, #f0ece6 0deg)` }}>
                      <span className="grid size-12 place-items-center rounded-full bg-white">{completeness}%</span>
                    </div>
                    <div><h2 className="font-bold">Profile strength</h2><p className="text-sm text-stone-500">{completeness === 100 ? 'All set. Your profile is complete.' : 'Complete profiles get more connections.'}</p></div>
                  </div>
                  {missing.length > 0 && (
                    <ul className="mt-4 space-y-1">
                      {missing.map((item) => <li key={item}><a href="/members/me/edit/" className="flex items-center gap-2 rounded-xl px-2 py-1.5 text-sm font-medium text-brand-800 hover:bg-brand-50"><CirclePlus className="size-4" aria-hidden />{item}</a></li>)}
                    </ul>
                  )}
                </Card>
              )}
              {(profile.teaching.length > 0 || profile.specializations.length > 0) && (
                <Card className="space-y-4 p-5">
                  {profile.teaching.length > 0 && (
                    <div><h2 className="mb-2 flex items-center gap-2 text-sm font-bold"><BookOpen className="size-4 text-brand-500" aria-hidden />Teaches</h2>
                      <ul className="flex flex-wrap gap-1.5">{profile.teaching.map((t) => <li key={t} className="rounded-full bg-stone-100 px-3 py-1 text-sm">{t}</li>)}</ul></div>
                  )}
                  {profile.specializations.length > 0 && (
                    <div><h2 className="mb-2 flex items-center gap-2 text-sm font-bold"><Sparkles className="size-4 text-brand-500" aria-hidden />Specializations</h2>
                      <ul className="flex flex-wrap gap-1.5">{profile.specializations.map((t) => <li key={t} className="rounded-full bg-brand-50 px-3 py-1 text-sm text-brand-900">{t}</li>)}</ul></div>
                  )}
                </Card>
              )}
              {(profile.email || profile.phone) && (
                <Card className="space-y-3 p-5">
                  <h2 className="text-sm font-bold">Contact</h2>
                  {profile.email && <p className="flex items-center gap-2 text-sm"><Mail className="size-4 shrink-0 text-brand-500" aria-hidden /><a href={`mailto:${profile.email}`} className="truncate hover:underline">{profile.email}</a><Chip chip={chips.email} /></p>}
                  {profile.phone && <p className="flex items-center gap-2 text-sm"><Phone className="size-4 shrink-0 text-brand-500" aria-hidden /><a href={`tel:${profile.phone}`} className="hover:underline">{profile.phone}</a><Chip chip={chips.phone} /></p>}
                </Card>
              )}
              {show.connections && connections.length > 0 && (
                <Card id="sec-connections" className="scroll-mt-24 p-5">
                  <h2 className="mb-3 text-sm font-bold">Connections</h2>
                  <div className="grid grid-cols-3 gap-3">
                    {connections.map((c) => (
                      <a key={c.username} href={c.url} title={c.name} className="flex flex-col items-center gap-1.5 text-center">
                        <Avatar person={c} size="md" /><span className="line-clamp-2 text-xs font-medium">{c.name}</span>
                      </a>
                    ))}
                  </div>
                </Card>
              )}
              {isOwner && (
                <Card as="nav" className="p-2">
                  {[['/members/connections/', 'My connections', UsersRound], ['/members/', 'Feed', Newspaper], ['/members/directory/', 'Browse eProfiles', Search], ['/members/me/privacy/', 'Privacy and account', ShieldCheck]].map(([href, label, Icon]) => (
                    <AppLink key={href} href={href} className="flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-semibold text-stone-700 hover:bg-stone-50">
                      <Icon className="size-4.5 text-stone-400" aria-hidden /><span className="flex-1">{label}</span><ChevronRight className="size-4 text-stone-300" aria-hidden />
                    </AppLink>
                  ))}
                </Card>
              )}
              {reportUrl && <p className="text-center"><a href={reportUrl} className="inline-flex items-center gap-1.5 text-sm text-stone-500 hover:text-ink"><Flag className="size-3.5" aria-hidden />Report this profile</a></p>}
            </aside>
          </div>
        </Container>
      </div>
      {viewing >= 0 && <Lightbox personal photos={pictures} index={viewing} onChange={setViewing} onClose={() => setViewing(-1)} />}
    </>
  )
}
