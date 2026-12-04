import { Bell, CalendarDays, ChevronRight, MessageSquare, Newspaper, Search, UsersRound } from 'lucide-react'
import { usePage } from '@inertiajs/react'
import { AppLink } from '../../lib/links'
import { ButtonLink, Card, Container, cx } from '../ui'
import Avatar from './Avatar'

const NAV = [
  ['feed', '/members/', 'Feed', Newspaper],
  ['directory', '/members/directory/', 'Find colleagues', Search],
  ['network', '/members/connections/', 'My network', UsersRound],
  ['messages', '/members/messages/', 'Messages', MessageSquare],
  ['notifications', '/members/notifications/', 'Notifications', Bell],
  ['events', '/events/', 'Events', CalendarDays],
]

function MeCard({ side }) {
  const me = side.me
  if (!me) {
    return (
      <Card className="overflow-hidden">
        <div className="h-16 bg-gradient-to-br from-night to-brand-800" />
        <div className="p-5 text-center">
          <p className="text-sm text-stone-600">Set up your eProfile to connect with colleagues.</p>
          <ButtonLink href="/members/me/edit/" size="sm" className="mt-4 w-full">Set up my eProfile</ButtonLink>
        </div>
      </Card>
    )
  }
  return (
    <Card className="overflow-hidden text-center">
      <div className="h-16 bg-cover bg-center" style={{ backgroundImage: me.cover ? `url(${me.cover})` : 'radial-gradient(120% 160% at 100% 0%, #E67918 0%, rgba(230,121,24,0) 60%), linear-gradient(120deg,#1A1A1A,#7A3D08)' }} />
      <a href={me.url} className="-mt-9 inline-block"><Avatar person={me} size="lg" ring /></a>
      <div className="px-5 pb-4">
        <a href={me.url} className="mt-1 block font-bold hover:underline">{me.name}</a>
        <p className="mt-0.5 line-clamp-2 text-xs text-stone-500">{me.headline || 'Add a headline so colleagues know what you do'}</p>
      </div>
      <dl className="border-t border-line text-left text-sm">
        <AppLink href="/members/connections/?tab=connections" className="flex items-center justify-between px-5 py-2.5 hover:bg-stone-50">
          <dt className="text-stone-500">Connections</dt><dd className="font-bold">{side.connectionCount}</dd>
        </AppLink>
        {side.pendingRequests > 0 && (
          <AppLink href="/members/connections/?tab=invitations" className="flex items-center justify-between px-5 py-2.5 hover:bg-stone-50">
            <dt className="text-stone-500">Requests waiting</dt><dd className="font-bold text-brand-600">{side.pendingRequests}</dd>
          </AppLink>
        )}
        {side.completeness < 100 && (
          <a href="/members/me/edit/" className="flex items-center justify-between px-5 py-2.5 hover:bg-stone-50">
            <dt className="text-stone-500">Profile strength</dt><dd className="font-bold">{side.completeness}%</dd>
          </a>
        )}
      </dl>
      {!me.published && (
        <div className="border-t border-line p-4"><ButtonLink href={me.url} size="sm" className="w-full">Publish my eProfile</ButtonLink></div>
      )}
    </Card>
  )
}

function Nav({ active }) {
  const { auth } = usePage().props
  const unread = auth.user?.unread || 0
  return (
    <nav aria-label="eProfiles"
      className="-mx-5 flex gap-2 overflow-x-auto px-5 [scrollbar-width:none] sm:mx-0 sm:px-0 lg:block lg:rounded-[var(--radius-card)] lg:bg-white lg:p-2 lg:shadow-[var(--shadow-card)]">
      {NAV.map(([key, href, label, Icon]) => (
        <AppLink key={key} href={href} aria-current={active === key ? 'page' : undefined}
          className={cx('flex shrink-0 items-center gap-2 rounded-full px-4 py-2 text-sm font-semibold whitespace-nowrap ring-1 transition lg:gap-3 lg:rounded-xl lg:px-3 lg:py-2.5 lg:ring-0',
            active === key ? 'bg-ink text-white ring-ink lg:bg-brand-50 lg:text-brand-800' : 'bg-white text-stone-700 ring-line hover:bg-stone-50')}>
          <Icon className={cx('size-4.5', active === key ? 'text-white lg:text-brand-600' : 'text-stone-400')} aria-hidden />
          <span className="lg:flex-1">{label}</span>
          {key === 'messages' && auth.user?.unreadMessages > 0 && <span className="rounded-full bg-brand-600 px-1.5 text-[0.65rem] leading-4.5 font-bold text-white">{auth.user.unreadMessages}</span>}
          {key === 'notifications' && unread > 0 && <span className="rounded-full bg-red-600 px-1.5 text-[0.65rem] leading-4.5 font-bold text-white">{unread}</span>}
          <ChevronRight className="hidden size-4 text-stone-300 lg:block" aria-hidden />
        </AppLink>
      ))}
    </nav>
  )
}

function Guest() {
  return (
    <Card className="p-6 text-center">
      <UsersRound className="mx-auto size-9 text-brand-500" aria-hidden />
      <h2 className="mt-3 font-bold">ELTAN eProfiles</h2>
      <p className="mt-1.5 text-sm text-stone-600">The professional network of English language teachers and lecturers in Nigeria.</p>
      <ButtonLink href={`/accounts/login/?next=${encodeURIComponent(typeof window !== 'undefined' ? window.location.pathname : '/members/')}`} size="sm" className="mt-5 w-full">Sign in</ButtonLink>
      <ButtonLink href="/subscribe/" size="sm" variant="secondary" className="mt-2 w-full">Become a member</ButtonLink>
    </Card>
  )
}

/* The eProfiles pages: who I am and where to go on the left, the page in the middle, extras on the right. */
export default function NetworkLayout({ side, active, aside, children }) {
  const { auth } = usePage().props
  return (
    <div className="bg-[#f4f2ee]">
      <Container className={cx('grid grid-cols-[minmax(0,1fr)] gap-4 py-5 sm:py-8 lg:gap-6', aside ? 'lg:grid-cols-[15rem_minmax(0,1fr)_19rem]' : 'lg:grid-cols-[15rem_minmax(0,1fr)]')}>
        <aside className="min-w-0 space-y-4 lg:sticky lg:top-24 lg:self-start">
          {auth.user ? <><div className="hidden lg:block"><MeCard side={side} /></div><Nav active={active} /></> : <Guest />}
        </aside>
        <main className="min-w-0 space-y-4">{children}</main>
        {aside && <aside className="hidden space-y-4 lg:sticky lg:top-24 lg:block lg:self-start">{aside}</aside>}
      </Container>
    </div>
  )
}
