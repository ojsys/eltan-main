import { useEffect, useRef, useState } from 'react'
import { Head, usePage } from '@inertiajs/react'
import {
  Bell, ChevronDown, LayoutDashboard, PencilRuler, LogOut, Menu, MessageSquare, UserRound, X, Mail, Phone, Globe,
} from 'lucide-react'
import { brandIcon } from '../components/BrandIcons'
import { AppLink, isActive } from '../lib/links'
import { ButtonLink, Container, cx } from '../components/ui'
import Toasts from '../components/Toasts'

const PRIMARY = [
  { href: '/about/', label: 'About' },
  { href: '/events/', label: 'Events' },
  { href: '/news/', label: 'News' },
  { href: '/members/', label: 'eProfiles' },
  { href: '/jeltan/', label: 'JELTAN' },
  { href: '/resources/', label: 'Resources' },
]

const MORE = [
  { href: '/sigs/', label: 'Special Interest Groups', hint: 'Join colleagues who share your focus' },
  { href: '/gallery/', label: 'Gallery', hint: 'Photos from ELTAN events' },
  { href: '/conferences/', label: 'Conferences', hint: 'The annual national conference' },
  { href: '/newsletters/', label: 'Newsletters', hint: 'Past issues to download' },
  { href: '/accounts/member_search/', label: 'Verify a member', hint: 'Check an ELTAN membership' },
  { href: '/conference-certificate/', label: 'Conference certificates', hint: 'Find and download yours' },
]

function Logo({ site, light }) {
  return (
    <AppLink href="/" className="group flex items-center gap-2.5" aria-label="ELTAN home">
      <img
        src={site.logo || '/static/images/logo-eltan.jpeg'}
        alt=""
        className="size-10 rounded-xl object-cover ring-1 ring-black/5 transition group-hover:scale-[1.03]"
      />
      <span className="leading-none">
        <span className={cx('block text-lg font-extrabold tracking-tight', light ? 'text-white' : 'text-ink')}>{site.name}</span>
        <span className={cx('hidden text-[0.68rem] font-medium tracking-wide whitespace-nowrap sm:block lg:hidden xl:block', light ? 'text-stone-400' : 'text-stone-500')}>
          English Language Teachers Association of Nigeria
        </span>
      </span>
    </AppLink>
  )
}

function useOutside(ref, onOutside, active) {
  useEffect(() => {
    if (!active) return undefined
    const handle = (event) => { if (ref.current && !ref.current.contains(event.target)) onOutside() }
    const key = (event) => { if (event.key === 'Escape') onOutside() }
    document.addEventListener('mousedown', handle)
    document.addEventListener('keydown', key)
    return () => { document.removeEventListener('mousedown', handle); document.removeEventListener('keydown', key) }
  }, [ref, onOutside, active])
}

function Dropdown({ label, children, align = 'left', buttonClass }) {
  const [open, setOpen] = useState(false)
  const ref = useRef(null)
  useOutside(ref, () => setOpen(false), open)
  const { url } = usePage()
  useEffect(() => setOpen(false), [url])
  return (
    <div className="relative" ref={ref}>
      <button type="button" aria-expanded={open} onClick={() => setOpen((v) => !v)} className={buttonClass}>
        {label}
      </button>
      {open && (
        <div className={cx('absolute top-full z-50 mt-2 w-72 animate-toast rounded-2xl bg-white p-2 shadow-[var(--shadow-lift)]', align === 'right' ? 'right-0' : 'left-0')}>
          {children}
        </div>
      )}
    </div>
  )
}

/* The unread-messages badge, kept current between page loads. There is no push
   on the hosting, so it asks: a tiny request every 30 seconds while the tab is open. */
function useUnreadMessages(user) {
  const [unread, setUnread] = useState(user?.unreadMessages || 0)
  useEffect(() => setUnread(user?.unreadMessages || 0), [user?.unreadMessages])
  useEffect(() => {
    if (!user) return undefined
    const check = async () => {
      if (document.hidden) return
      try {
        const response = await fetch('/members/messages/updates/?light=1', { credentials: 'same-origin', headers: { Accept: 'application/json' } })
        if (response.ok) setUnread((await response.json()).unread)
      } catch { /* next time */ }
    }
    const timer = setInterval(check, 30000)
    document.addEventListener('visibilitychange', check)
    return () => { clearInterval(timer); document.removeEventListener('visibilitychange', check) }
  }, [user])
  return unread
}

function Header() {
  const { auth, site, urls } = usePage().props
  const { url } = usePage()
  const user = auth.user
  const unreadMessages = useUnreadMessages(user)
  const [menuOpen, setMenuOpen] = useState(false)
  const [scrolled, setScrolled] = useState(false)

  useEffect(() => setMenuOpen(false), [url])
  useEffect(() => {
    const onScroll = () => setScrolled(window.scrollY > 8)
    onScroll()
    window.addEventListener('scroll', onScroll, { passive: true })
    return () => window.removeEventListener('scroll', onScroll)
  }, [])
  useEffect(() => {
    document.body.style.overflow = menuOpen ? 'hidden' : ''
    return () => { document.body.style.overflow = '' }
  }, [menuOpen])

  const navLink = (item) => (
    <AppLink
      key={item.href}
      href={item.href}
      aria-current={isActive(url, item.href) ? 'page' : undefined}
      className={cx(
        'rounded-full px-3.5 py-2 text-[0.92rem] font-semibold transition',
        isActive(url, item.href) ? 'bg-brand-50 text-brand-700' : 'text-stone-600 hover:bg-stone-100 hover:text-ink',
      )}
    >
      {item.label}
    </AppLink>
  )

  return (
    <header
      className={cx(
        'sticky top-0 z-40 border-b transition-[background,box-shadow,border-color] duration-200',
        scrolled ? 'border-line bg-white/85 shadow-[0_4px_20px_-12px_rgb(23_24_26/0.25)] backdrop-blur-xl' : 'border-transparent bg-white',
      )}
    >
      <Container className="flex h-[4.25rem] items-center gap-4">
        <Logo site={site} />

        <nav aria-label="Main" className="ml-6 hidden items-center gap-0.5 lg:flex">
          {PRIMARY.map(navLink)}
          <Dropdown
            label={<>More <ChevronDown className="size-4" aria-hidden /></>}
            buttonClass="inline-flex items-center gap-1 rounded-full px-3.5 py-2 text-[0.92rem] font-semibold text-stone-600 transition hover:bg-stone-100 hover:text-ink"
          >
            {MORE.map((item) => (
              <AppLink key={item.href} href={item.href} className="block rounded-xl px-3 py-2.5 transition hover:bg-stone-50">
                <span className="block text-sm font-semibold text-ink">{item.label}</span>
                <span className="block text-xs text-stone-500">{item.hint}</span>
              </AppLink>
            ))}
          </Dropdown>
        </nav>

        <div className="ml-auto flex items-center gap-2">
          {user ? (
            <>
              <AppLink
                href="/members/messages/"
                className="relative grid size-10 place-items-center rounded-full text-stone-600 transition hover:bg-stone-100 hover:text-ink"
                aria-label={unreadMessages ? `${unreadMessages} unread conversations` : 'Messages'}
              >
                <MessageSquare className="size-5" aria-hidden />
                {unreadMessages > 0 && (
                  <span className="absolute top-1.5 right-1.5 grid min-w-4.5 place-items-center rounded-full bg-brand-600 px-1 text-[0.65rem] leading-4.5 font-bold text-white ring-2 ring-white">
                    {unreadMessages > 9 ? '9+' : unreadMessages}
                  </span>
                )}
              </AppLink>
              <a
                href="/members/notifications/"
                className="relative grid size-10 place-items-center rounded-full text-stone-600 transition hover:bg-stone-100 hover:text-ink"
                aria-label={user.unread ? `${user.unread} unread notifications` : 'Notifications'}
              >
                <Bell className="size-5" aria-hidden />
                {user.unread > 0 && (
                  <span className="absolute top-1.5 right-1.5 grid min-w-4.5 place-items-center rounded-full bg-red-600 px-1 text-[0.65rem] leading-4.5 font-bold text-white ring-2 ring-white">
                    {user.unread > 9 ? '9+' : user.unread}
                  </span>
                )}
              </a>
              <Dropdown
                align="right"
                label={
                  <>
                    <span className="grid size-9 place-items-center rounded-full bg-gradient-to-br from-brand-400 to-brand-600 text-xs font-bold text-white">{user.initials}</span>
                    <span className="hidden max-w-[9rem] truncate text-sm font-semibold sm:block">{user.firstName || 'Account'}</span>
                    <ChevronDown className="hidden size-4 text-stone-500 sm:block" aria-hidden />
                  </>
                }
                buttonClass="flex items-center gap-2 rounded-full py-0.5 pr-2 pl-0.5 transition hover:bg-stone-100"
              >
                <div className="border-b border-line px-3 pt-1.5 pb-3">
                  <p className="truncate text-sm font-bold">{user.name}</p>
                  <p className="truncate text-xs text-stone-500">{user.email}</p>
                </div>
                <div className="pt-1.5">
                  <AppLink href="/dash/" className="flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-medium hover:bg-stone-50"><LayoutDashboard className="size-4 text-stone-500" aria-hidden />Dashboard</AppLink>
                  {user.isStaff && <AppLink href="/staff/" className="flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-medium hover:bg-stone-50"><PencilRuler className="size-4 text-stone-500" aria-hidden />Staff dashboard</AppLink>}
                  <a href="/members/me/" className="flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-medium hover:bg-stone-50"><UserRound className="size-4 text-stone-500" aria-hidden />My eProfile</a>
                  <a href={urls.logout} className="flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-medium text-red-700 hover:bg-red-50"><LogOut className="size-4" aria-hidden />Sign out</a>
                </div>
              </Dropdown>
            </>
          ) : (
            <div className="hidden items-center gap-2 sm:flex">
              <ButtonLink href="/accounts/login/" variant="ghost" size="sm">Sign in</ButtonLink>
              <ButtonLink href="/accounts/register/" size="sm">Join ELTAN</ButtonLink>
            </div>
          )}
          <button
            type="button"
            className="grid size-10 place-items-center rounded-full text-ink transition hover:bg-stone-100 lg:hidden"
            aria-label={menuOpen ? 'Close menu' : 'Open menu'}
            aria-expanded={menuOpen}
            onClick={() => setMenuOpen((v) => !v)}
          >
            {menuOpen ? <X className="size-5.5" /> : <Menu className="size-5.5" />}
          </button>
        </div>
      </Container>

      {menuOpen && (
        <div className="fixed inset-x-0 top-[4.25rem] bottom-0 z-40 overflow-y-auto border-t border-line bg-white lg:hidden">
          <Container className="py-5">
            <nav aria-label="Main" className="grid gap-1">
              <AppLink href="/" className={cx('rounded-2xl px-4 py-3 text-lg font-bold', isActive(url, '/') ? 'bg-brand-50 text-brand-700' : 'hover:bg-stone-50')}>Home</AppLink>
              {PRIMARY.map((item) => (
                <AppLink key={item.href} href={item.href} className={cx('rounded-2xl px-4 py-3 text-lg font-bold', isActive(url, item.href) ? 'bg-brand-50 text-brand-700' : 'hover:bg-stone-50')}>
                  {item.label}
                </AppLink>
              ))}
            </nav>
            <div className="mt-4 grid grid-cols-2 gap-1 border-t border-line pt-4">
              {MORE.map((item) => (
                <AppLink key={item.href} href={item.href} className="rounded-xl px-4 py-2.5 text-sm font-semibold text-stone-600 hover:bg-stone-50">{item.label}</AppLink>
              ))}
            </div>
            {!user && (
              <div className="mt-6 grid gap-2 border-t border-line pt-6">
                <ButtonLink href="/accounts/register/" size="lg">Join ELTAN</ButtonLink>
                <ButtonLink href="/accounts/login/" variant="secondary" size="lg">Sign in</ButtonLink>
              </div>
            )}
          </Container>
        </div>
      )}
    </header>
  )
}

function Footer() {
  const { site, auth } = usePage().props
  const columns = [
    {
      title: 'Explore',
      links: [
        ['About ELTAN', '/about/'], ['Events', '/events/'], ['News', '/news/'],
        ['Special Interest Groups', '/sigs/'], ['Resources', '/resources/'], ['JELTAN journal', '/jeltan/'],
      ],
    },
    {
      title: 'Members',
      links: [
        ['Join ELTAN', '/accounts/register/'],
        auth.user ? ['Dashboard', '/dash/'] : ['Sign in', '/accounts/login/'],
        ['eProfiles', '/members/'], ['Verify a member', '/accounts/member_search/'],
        ['Conference certificates', '/conference-certificate/'],
      ],
    },
  ]
  return (
    <footer id="contact" className="relative overflow-hidden bg-night text-stone-300">
      <div aria-hidden className="pointer-events-none absolute -top-40 right-0 size-[30rem] rounded-full bg-brand-500/10 blur-3xl" />
      <Container className="relative grid gap-12 py-16 md:grid-cols-[1.4fr_1fr_1fr_1.2fr]">
        <div>
          <Logo site={site} light />
          <p className="mt-5 max-w-xs text-sm leading-relaxed text-stone-400">{site.description}</p>
          <div className="mt-6 flex gap-2">
            {site.socials.map((link) => {
              const Icon = brandIcon(link.platform) || Globe
              return (
                <a key={link.url} href={link.url} target="_blank" rel="noopener noreferrer" aria-label={link.platform}
                  className="grid size-10 place-items-center rounded-full bg-white/5 text-stone-300 ring-1 ring-white/10 transition hover:bg-brand-500 hover:text-white">
                  <Icon className="size-4.5" aria-hidden />
                </a>
              )
            })}
          </div>
        </div>
        {columns.map((column) => (
          <div key={column.title}>
            <h2 className="text-sm font-bold text-white">{column.title}</h2>
            <ul className="mt-4 space-y-2.5 text-sm">
              {column.links.map(([label, href]) => (
                <li key={href}><AppLink href={href} className="transition hover:text-brand-300">{label}</AppLink></li>
              ))}
            </ul>
          </div>
        ))}
        <div>
          <h2 className="text-sm font-bold text-white">Contact</h2>
          <ul className="mt-4 space-y-3 text-sm">
            <li><a href={`mailto:${site.email}`} className="inline-flex items-center gap-2.5 transition hover:text-brand-300"><Mail className="size-4 text-brand-400" aria-hidden />{site.email}</a></li>
            <li><a href={`tel:${site.phone.replace(/\s/g, '')}`} className="inline-flex items-center gap-2.5 transition hover:text-brand-300"><Phone className="size-4 text-brand-400" aria-hidden />{site.phone}</a></li>
          </ul>
        </div>
      </Container>
      <div className="border-t border-white/10">
        <Container className="flex flex-col gap-2 py-6 text-xs text-stone-500 sm:flex-row sm:items-center sm:justify-between">
          <p>© {new Date().getFullYear()} {site.longName} (ELTAN). All rights reserved.</p>
          <p>Incorporated as a non-profit organisation in 2008.</p>
        </Container>
      </div>
    </footer>
  )
}

export default function SiteLayout({ children }) {
  const { meta } = usePage().props
  return (
    <div className="flex min-h-dvh flex-col">
      {meta?.description && (
        <Head>
          <meta name="description" content={meta.description} head-key="description" />
        </Head>
      )}
      <a href="#main" className="sr-only z-50 rounded-full bg-ink px-4 py-2 text-white focus:not-sr-only focus:fixed focus:top-3 focus:left-3">
        Skip to content
      </a>
      <Header />
      <Toasts />
      <main id="main" className="flex-1">{children}</main>
      <Footer />
    </div>
  )
}
