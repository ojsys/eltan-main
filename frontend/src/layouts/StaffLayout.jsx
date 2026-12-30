import { useEffect, useState } from 'react'
import { usePage } from '@inertiajs/react'
import { ExternalLink, Menu, Plus, X } from 'lucide-react'
import Toasts from '../components/Toasts'
import { ButtonLink, cx } from '../components/ui'
import { AppLink, isActive } from '../lib/links'
import { staffIcon } from '../lib/staffIcons'

function Nav({ groups, url }) {
  return (
    <nav aria-label="Staff" className="space-y-6">
      {groups.map((group) => (
        <div key={group.title || 'main'}>
          {group.title && <h2 className="mb-1.5 px-3 text-xs font-bold text-stone-500">{group.title}</h2>}
          <ul className="space-y-0.5">
            {group.items.map((item) => {
              const Icon = staffIcon(item.icon)
              const on = isActive(url, item.url, { exact: item.exact })
              return (
                <li key={item.url}>
                  <AppLink href={item.url} aria-current={on ? 'page' : undefined}
                    className={cx('flex items-center gap-3 rounded-xl px-3 py-2 text-sm font-semibold transition', on ? 'bg-brand-50 text-brand-800' : 'text-stone-600 hover:bg-stone-100 hover:text-ink')}>
                    <Icon className={cx('size-4.5 shrink-0', on ? 'text-brand-600' : 'text-stone-400')} aria-hidden />{item.label}
                  </AppLink>
                </li>
              )
            })}
          </ul>
        </div>
      ))}
    </nav>
  )
}

/* The staff desk: a sidebar of what this person may edit, and the page beside it. */
export default function StaffLayout({ children }) {
  const { desk, site } = usePage().props
  const { url } = usePage()
  const [open, setOpen] = useState(false)
  useEffect(() => setOpen(false), [url])
  return (
    <div className="min-h-dvh bg-paper">
      <a href="#main" className="sr-only z-50 rounded-full bg-ink px-4 py-2 text-white focus:not-sr-only focus:fixed focus:top-3 focus:left-3">Skip to content</a>
      <header className="sticky top-0 z-40 flex h-16 items-center gap-3 border-b border-line bg-white px-4 sm:px-6">
        <button type="button" aria-expanded={open} aria-label={open ? 'Close menu' : 'Open menu'} onClick={() => setOpen((v) => !v)}
          className="grid size-10 place-items-center rounded-full hover:bg-stone-100 lg:hidden">{open ? <X className="size-5" /> : <Menu className="size-5" />}</button>
        <AppLink href="/staff/" className="flex items-center gap-2.5">
          <img src={site.logo || '/static/images/logo-eltan.jpeg'} alt="" className="size-9 rounded-xl object-cover ring-1 ring-black/5" />
          <span className="font-extrabold tracking-tight">{site.name} <span className="font-semibold text-stone-500">staff</span></span>
        </AppLink>
        <div className="ml-auto flex items-center gap-2">
          <AppLink href="/" className="hidden items-center gap-1.5 rounded-full px-3 py-2 text-sm font-semibold text-stone-600 hover:bg-stone-100 sm:inline-flex">View site<ExternalLink className="size-4" aria-hidden /></AppLink>
          {desk.canCreateEvent && !url.startsWith(desk.newEventUrl) && <ButtonLink href={desk.newEventUrl} size="sm"><Plus className="size-4" aria-hidden />New event</ButtonLink>}
        </div>
      </header>
      <Toasts />
      <div className="flex">
        <aside className="sticky top-16 hidden h-[calc(100dvh-4rem)] w-64 shrink-0 overflow-y-auto border-r border-line bg-white px-3 py-6 lg:block">
          <Nav groups={desk.groups} url={url} />
        </aside>
        {open && <div className="fixed inset-x-0 top-16 bottom-0 z-30 overflow-y-auto bg-white px-4 py-6 lg:hidden"><Nav groups={desk.groups} url={url} /></div>}
        <main id="main" className="min-w-0 flex-1 px-4 py-8 sm:px-8"><div className="mx-auto max-w-6xl">{children}</div></main>
      </div>
    </div>
  )
}

export function DeskTitle({ title, intro, children }) {
  return (
    <div className="mb-7 flex flex-wrap items-end justify-between gap-4">
      <div className="min-w-0">
        <h1 className="text-2xl font-extrabold tracking-tight text-balance sm:text-3xl">{title}</h1>
        {intro && <p className="mt-1.5 max-w-2xl text-stone-600">{intro}</p>}
      </div>
      {children && <div className="flex flex-wrap items-center gap-2">{children}</div>}
    </div>
  )
}

export function Pager({ page, pages, href }) {
  if (pages < 2) return null
  return (
    <div className="mt-6 flex items-center justify-between text-sm text-stone-600">
      {page > 1 ? <ButtonLink href={href(page - 1)} size="sm" variant="secondary">Previous</ButtonLink> : <span />}
      <span>Page {page} of {pages}</span>
      {page < pages ? <ButtonLink href={href(page + 1)} size="sm" variant="secondary">Next</ButtonLink> : <span />}
    </div>
  )
}

export const staffLayout = (page) => <StaffLayout>{page}</StaffLayout>
