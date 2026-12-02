import { useMemo, useState } from 'react'
import { Head } from '@inertiajs/react'
import { ArrowRight, MailCheck, Search, Send, UserPlus, UserMinus } from 'lucide-react'
import { AppLink } from '../../lib/links'
import { ago, formatDate } from '../../lib/format'
import { postForm } from '../../lib/http'
import { Button, ButtonLink, Card, cx } from '../../components/ui'
import Avatar from '../../components/profiles/Avatar'
import NetworkLayout from '../../components/profiles/NetworkLayout'
import PersonCard from '../../components/profiles/PersonCard'

function Row({ person, when, children }) {
  return (
    <li className="flex flex-wrap items-center gap-3 px-5 py-4 sm:flex-nowrap">
      <a href={person.url}><Avatar person={person} size="md" /></a>
      <div className="min-w-0 flex-1">
        <a href={person.url} className="font-bold hover:underline">{person.name}</a>
        {person.headline && <p className="truncate text-sm text-stone-500">{person.headline}</p>}
        <p className="text-xs text-stone-400">{when}</p>
      </div>
      <div className="flex w-full justify-end gap-2 sm:w-auto">{children}</div>
    </li>
  )
}

function Empty({ icon: Icon, children }) {
  return <p className="flex items-center justify-center gap-2 px-6 py-12 text-center text-stone-500"><Icon className="size-5" aria-hidden />{children}</p>
}

export default function Network({ side, tab, incoming, outgoing, connected, suggestions, canConnect }) {
  const [find, setFind] = useState('')
  const here = typeof window !== 'undefined' ? window.location.pathname + window.location.search : ''
  const shown = useMemo(() => {
    const q = find.trim().toLowerCase()
    return q ? connected.filter((p) => `${p.name} ${p.headline}`.toLowerCase().includes(q)) : connected
  }, [find, connected])

  const tabs = [
    ['invitations', 'Invitations', incoming.length, true],
    ['connections', 'Connections', connected.length, false],
    ['sent', 'Sent', outgoing.length, false],
  ]

  return (
    <>
      <Head title="My network" />
      <NetworkLayout side={side} active="network">
        <Card className="overflow-hidden">
          <div className="flex items-center justify-between gap-3 px-5 pt-5">
            <h1 className="text-2xl font-extrabold tracking-tight">My network</h1>
            <ButtonLink href="/members/directory/" variant="secondary" size="sm"><Search className="size-4" aria-hidden /><span className="hidden sm:inline">Find colleagues</span></ButtonLink>
          </div>
          <nav aria-label="Network" className="mt-3 flex gap-1 overflow-x-auto overflow-y-hidden border-b border-line px-3 [scrollbar-width:none]">
            {tabs.map(([key, label, count, hot]) => (
              <AppLink key={key} href={`/members/connections/?tab=${key}`} preserveScroll aria-current={tab === key ? 'page' : undefined}
                className={cx('relative inline-flex items-center gap-2 px-3 py-3 text-sm font-semibold whitespace-nowrap',
                  tab === key ? 'text-ink after:absolute after:inset-x-2 after:-bottom-px after:h-[3px] after:rounded-t after:bg-brand-500' : 'text-stone-500 hover:text-ink')}>
                {label}
                {count > 0 && <span className={cx('grid h-5 min-w-5 place-items-center rounded-full px-1.5 text-[0.7rem] font-bold', hot ? 'bg-red-600 text-white' : 'bg-stone-100 text-stone-600')}>{count}</span>}
              </AppLink>
            ))}
          </nav>

          {tab === 'invitations' && (incoming.length ? (
            <ul className="divide-y divide-line">
              {incoming.map((p) => (
                <Row key={p.id} person={p} when={`Wants to connect · ${ago(p.since)}`}>
                  <Button variant="ghost" size="sm" onClick={() => postForm(p.respondUrl, { accept: '0', next: here })}>Ignore</Button>
                  <Button size="sm" onClick={() => postForm(p.respondUrl, { accept: '1', next: here })}>Accept</Button>
                </Row>
              ))}
            </ul>
          ) : <Empty icon={MailCheck}>No invitations waiting. When someone asks to connect, it appears here.</Empty>)}

          {tab === 'sent' && (outgoing.length ? (
            <ul className="divide-y divide-line">
              {outgoing.map((p) => (
                <Row key={p.id} person={p} when={`Sent ${ago(p.since)} ago`}>
                  <Button variant="secondary" size="sm" onClick={() => postForm(p.withdrawUrl, { next: here })}>Withdraw</Button>
                </Row>
              ))}
            </ul>
          ) : <Empty icon={Send}>No requests waiting on a reply.</Empty>)}

          {tab === 'connections' && (connected.length ? (
            <>
              <div className="mx-5 mt-4 flex items-center gap-2 rounded-full bg-stone-50 px-4 ring-1 ring-stone-300 focus-within:ring-2 focus-within:ring-brand-500">
                <Search className="size-4 text-stone-400" aria-hidden />
                <label htmlFor="net-find" className="sr-only">Search your connections</label>
                <input id="net-find" type="search" value={find} onChange={(e) => setFind(e.target.value)}
                  placeholder={`Search your ${connected.length} connection${connected.length === 1 ? '' : 's'}`} className="min-w-0 flex-1 bg-transparent py-2.5 text-sm focus:outline-none" />
              </div>
              {shown.length ? (
                <ul className="divide-y divide-line">
                  {shown.map((p) => (
                    <Row key={p.username} person={p} when={`Connected ${formatDate(p.since)}`}>
                      <ButtonLink href={p.url} variant="secondary" size="sm">View</ButtonLink>
                      <Button variant="ghost" size="sm" aria-label={`Remove ${p.name} from your connections`}
                        onClick={() => window.confirm(`Remove ${p.name} from your connections?`) && postForm(p.removeUrl, { next: here })}>
                        <UserMinus className="size-4" aria-hidden />
                      </Button>
                    </Row>
                  ))}
                </ul>
              ) : <Empty icon={Search}>No connection matches that name.</Empty>}
            </>
          ) : <Empty icon={UserPlus}>No connections yet. Find colleagues in eProfiles and connect with them.</Empty>)}
        </Card>

        {suggestions.length > 0 && (
          <section>
            <div className="mb-3 flex items-center justify-between px-1">
              <h2 className="text-sm font-bold text-stone-500">People you may know</h2>
              <AppLink href="/members/directory/" className="flex items-center gap-1 text-sm font-semibold text-brand-700 hover:underline">See all <ArrowRight className="size-4" aria-hidden /></AppLink>
            </div>
            <div className="grid grid-cols-2 gap-3 sm:gap-4 md:grid-cols-3">
              {suggestions.map((person) => <PersonCard key={person.username} person={person} canConnect={canConnect} />)}
            </div>
          </section>
        )}
      </NetworkLayout>
    </>
  )
}
