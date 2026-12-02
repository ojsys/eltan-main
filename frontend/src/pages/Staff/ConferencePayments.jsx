import { useState } from 'react'
import { Head, router } from '@inertiajs/react'
import { Ban, Building2, ChevronLeft, ChevronRight, MailCheck, MailWarning, Receipt, Search, Send, Zap } from 'lucide-react'
import { formatDate } from '../../lib/format'
import { Badge, Button, Card, Container, Eyebrow, cx } from '../../components/ui'

const naira = (n) => `₦${Number(n).toLocaleString('en-NG', { maximumFractionDigits: 0 })}`
const STATUS = { pending: ['brand', 'Pending'], completed: ['live', 'Confirmed'], failed: ['danger', 'Failed'] }

/* Staff: confirm conference payments and send tickets. */
export default function ConferencePayments({ registrations, page, pages, count, conferences, filters, summary, urls }) {
  const [q, setQ] = useState(filters.q)
  const here = typeof window !== 'undefined' ? window.location.pathname + window.location.search : urls.self
  const go = (change) => router.get(urls.self, { conference: filters.conference, status: filters.status, q, ...change }, { preserveState: true, preserveScroll: true })
  const post = (url, data, question) => {
    if (question && !window.confirm(question)) return
    router.post(url, { ...data, next: here }, { forceFormData: true, preserveScroll: true })
  }
  const tiles = [['Registrations', summary.total], ['Pending', summary.pending], ['Confirmed', summary.completed], ['Revenue confirmed', naira(summary.revenue)]]
  return (
    <>
      <Head title="Conference payments" />
      <Container className="py-10">
        <Eyebrow className="mb-2">Staff</Eyebrow>
        <h1 className="text-3xl font-extrabold tracking-tight">Conference payments</h1>
        <p className="mt-1 text-stone-600">Confirm payments, issue tickets, and catch up on ticket emails that did not go out.</p>

        <div className="mt-6 grid grid-cols-2 gap-3 md:grid-cols-4">
          {tiles.map(([label, value]) => <Card key={label} className="p-4"><p className="text-2xl font-extrabold">{value}</p><p className="text-xs text-stone-500">{label}</p></Card>)}
        </div>

        {summary.completed > 0 && (
          <Card className={cx('mt-4 flex flex-wrap items-center gap-3 p-4', summary.tickets_unsent ? 'bg-amber-50 ring-amber-200' : '')}>
            {summary.tickets_unsent
              ? <p className="flex flex-1 items-center gap-2 text-sm font-semibold text-amber-900"><MailWarning className="size-4" aria-hidden />{summary.tickets_unsent} confirmed registration{summary.tickets_unsent === 1 ? ' has' : 's have'} not received a ticket email.</p>
              : <p className="flex flex-1 items-center gap-2 text-sm text-stone-600"><MailCheck className="size-4 text-emerald-600" aria-hidden />All {summary.completed} confirmed registrations have been sent a ticket.</p>}
            {summary.tickets_unsent > 0 && <Button size="sm" onClick={() => post(urls.sendTickets, { conference: filters.conference, scope: 'missing' }, `Email a ticket to the ${summary.tickets_unsent} confirmed registration(s) that have not received one?`)}><Send className="size-4" aria-hidden />Send {summary.tickets_unsent} missing</Button>}
            <Button size="sm" variant="secondary" onClick={() => post(urls.sendTickets, { conference: filters.conference, scope: 'all' }, `Re-send the ticket to ALL ${summary.completed} confirmed registration(s)? People who already have one will get it again.`)}>Re-send to all {summary.completed}</Button>
          </Card>
        )}

        <div className="mt-6 flex flex-wrap items-center gap-2">
          <label htmlFor="cv-conf" className="sr-only">Conference</label>
          <select id="cv-conf" value={filters.conference} onChange={(e) => go({ conference: e.target.value, page: 1 })} className="rounded-full border-0 bg-white py-2 pr-8 pl-4 text-sm ring-1 ring-stone-300 focus:ring-2 focus:ring-brand-500">
            <option value="">All conferences</option>
            {conferences.map((c) => <option key={c.id} value={String(c.id)}>{c.label}</option>)}
          </select>
          {[['pending', 'Pending', summary.pending], ['completed', 'Confirmed', summary.completed], ['failed', 'Failed', summary.failed], ['all', 'All', summary.total]].map(([value, label, n]) => (
            <button key={value} type="button" aria-pressed={filters.status === value} onClick={() => go({ status: value, page: 1 })}
              className={cx('rounded-full px-3.5 py-1.5 text-sm font-semibold', filters.status === value ? 'bg-ink text-white' : 'text-stone-600 hover:bg-white')}>{label} <span className="opacity-60">{n}</span></button>
          ))}
          <form role="search" className="ml-auto flex items-center gap-2 rounded-full bg-white py-1 pr-1 pl-3.5 ring-1 ring-stone-300" onSubmit={(e) => { e.preventDefault(); go({ page: 1 }) }}>
            <Search className="size-4 text-stone-400" aria-hidden />
            <label htmlFor="cv-q" className="sr-only">Search registrations</label>
            <input id="cv-q" value={q} onChange={(e) => setQ(e.target.value)} placeholder="Name, email, reference or ticket" className="w-60 bg-transparent text-sm focus:outline-none" />
            <Button type="submit" size="sm" className="h-8">Search</Button>
          </form>
        </div>

        <Card className="mt-4 overflow-x-auto p-0">
          <table className="w-full min-w-[60rem] text-sm">
            <thead><tr className="border-b border-line text-left text-xs tracking-wide text-stone-500 uppercase">{['Registrant', 'Type', 'Amount', 'Reference', 'Status', 'Registered', ''].map((h) => <th key={h} className="px-4 py-3 font-semibold">{h}</th>)}</tr></thead>
            <tbody className="divide-y divide-line">
              {registrations.length ? registrations.map((r) => {
                const [tone, label] = STATUS[r.status] || ['neutral', r.status]
                return (
                  <tr key={r.id} className="align-top">
                    <td className="px-4 py-3"><p className="font-semibold">{r.name}</p><p className="text-xs text-stone-500">{[r.email, r.phone].filter(Boolean).join(' · ')}</p>{!filters.conference && <p className="text-xs text-stone-400">{r.conference}</p>}</td>
                    <td className="px-4 py-3 text-stone-600">{r.type}</td>
                    <td className="px-4 py-3 font-semibold">{naira(r.amount)}</td>
                    <td className="px-4 py-3"><span className="font-mono text-xs break-all text-stone-600">{r.reference || '—'}</span>{r.proofUrl && <a href={r.proofUrl} target="_blank" rel="noopener" className="mt-1 flex items-center gap-1 text-xs font-semibold text-brand-700 hover:underline"><Receipt className="size-3.5" aria-hidden />View proof</a>}</td>
                    <td className="px-4 py-3">
                      <Badge tone={tone}>{label}</Badge>
                      {r.status === 'completed' && <p className={cx('mt-1 text-xs', r.ticketSent ? 'text-emerald-700' : 'text-amber-700')} title={r.ticketError || undefined}>{r.ticketSent ? 'Ticket sent' : 'Ticket not sent'}</p>}
                      {r.verifiedBy && <p className="text-xs text-stone-400">by {r.verifiedBy}</p>}
                    </td>
                    <td className="px-4 py-3 whitespace-nowrap text-stone-600">{formatDate(r.registeredAt, { day: 'numeric', month: 'short', year: 'numeric', hour: '2-digit', minute: '2-digit' })}</td>
                    <td className="px-4 py-3">
                      {r.status === 'completed' ? (
                        <div className="flex flex-col items-end gap-1.5"><span className="font-mono text-xs font-semibold">{r.ticket}</span>
                          <Button size="sm" variant="secondary" className="h-8" onClick={() => post(r.urls.resend, {}, 'Re-send the ticket email to this registrant?')}><Send className="size-3.5" aria-hidden />Resend ticket</Button></div>
                      ) : (
                        <div className="flex flex-wrap justify-end gap-1.5">
                          {r.reference && <Button size="sm" className="h-8" onClick={() => post(r.urls.confirm, { method: 'paystack' })}><Zap className="size-3.5" aria-hidden />Verify &amp; confirm</Button>}
                          <Button size="sm" variant="secondary" className="h-8" onClick={() => post(r.urls.confirm, { method: 'manual' }, 'Confirm this as a verified bank/manual payment?')}><Building2 className="size-3.5" aria-hidden />Confirm bank</Button>
                          {r.status !== 'failed' && <Button size="sm" variant="ghost" className="h-8 text-red-700 hover:bg-red-50" onClick={() => post(r.urls.reject, {}, 'Mark this registration as failed?')}><Ban className="size-3.5" aria-hidden />Reject</Button>}
                        </div>
                      )}
                    </td>
                  </tr>
                )
              }) : <tr><td colSpan={7} className="px-4 py-12 text-center text-stone-500">No registrations match.</td></tr>}
            </tbody>
          </table>
        </Card>
        {pages > 1 && (
          <div className="mt-4 flex items-center justify-between text-sm text-stone-600">
            <span>{count} registrations · page {page} of {pages}</span>
            <div className="flex gap-2">
              <Button size="sm" variant="secondary" disabled={page <= 1} onClick={() => go({ page: page - 1 })}><ChevronLeft className="size-4" aria-hidden />Previous</Button>
              <Button size="sm" variant="secondary" disabled={page >= pages} onClick={() => go({ page: page + 1 })}>Next<ChevronRight className="size-4" aria-hidden /></Button>
            </div>
          </div>
        )}
      </Container>
    </>
  )
}
