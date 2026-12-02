import { useEffect, useRef } from 'react'
import { Head, useForm } from '@inertiajs/react'
import { CircleCheck, CircleX, ScanLine, Users } from 'lucide-react'
import { Alert, Button, Card, Container } from '../../components/ui'

/* Staff at the door: check registrants in by the ticket ID they show. */
export default function CheckIn({ event, result, confirmedCount, attendedCount, recent, adminUrl }) {
  const form = useForm({ ticket_id: '' })
  const input = useRef(null)
  useEffect(() => { input.current?.focus() }, [result])
  const percent = confirmedCount ? Math.round((attendedCount / confirmedCount) * 100) : 0
  return (
    <>
      <Head title={`Check-in — ${event.title}`} />
      <Container size="md" className="py-8 sm:py-12">
        <p className="text-sm font-semibold text-brand-600">Door check-in</p>
        <h1 className="mt-1 text-2xl font-extrabold tracking-tight sm:text-3xl">{event.title}</h1>
        <Card className="mt-6 p-5">
          <div className="flex items-center justify-between text-sm"><span className="flex items-center gap-2 font-semibold"><Users className="size-4 text-brand-500" aria-hidden />Checked in</span><span><strong className="text-lg">{attendedCount}</strong> of {confirmedCount} registrant{confirmedCount === 1 ? '' : 's'}</span></div>
          <div className="mt-3 h-2.5 overflow-hidden rounded-full bg-stone-100"><div className="h-full rounded-full bg-emerald-500 transition-[width] duration-500" style={{ width: `${percent}%` }} /></div>
        </Card>
        {result && (
          <Alert tone={result.ok ? 'success' : 'error'} className="mt-5 text-base">
            <span className="flex items-center gap-2 font-semibold">{result.ok ? <CircleCheck className="size-5" aria-hidden /> : <CircleX className="size-5" aria-hidden />}{result.message}</span>
          </Alert>
        )}
        <form className="mt-5 flex gap-2" onSubmit={(e) => { e.preventDefault(); form.post(window.location.pathname, { forceFormData: true, preserveScroll: true, onSuccess: () => form.reset() }) }}>
          <label htmlFor="ticket" className="sr-only">Ticket ID</label>
          <input id="ticket" ref={input} value={form.data.ticket_id} onChange={(e) => form.setData('ticket_id', e.target.value)} autoComplete="off" placeholder="Ticket ID"
            className="min-w-0 flex-1 rounded-2xl border-0 px-5 py-4 font-mono text-xl tracking-widest uppercase ring-2 ring-stone-300 focus:ring-brand-500 focus:outline-none" />
          <Button type="submit" size="lg" className="h-auto" disabled={form.processing || !form.data.ticket_id}><ScanLine className="size-5" aria-hidden />Check in</Button>
        </form>
        <p className="mt-2 text-sm text-stone-500">From the attendee’s confirmation email or registration page.</p>
        {recent.length > 0 && (
          <Card className="mt-8 p-5">
            <h2 className="mb-3 font-bold">Recently checked in</h2>
            <ul className="divide-y divide-line">
              {recent.map((r) => (
                <li key={`${r.ticket}-${r.at}`} className="flex items-center justify-between py-2.5 text-sm">
                  <span className="font-medium">{r.name}</span>
                  <span className="text-stone-500">{new Date(r.at).toLocaleTimeString('en-GB', { hour: 'numeric', minute: '2-digit' })}</span>
                </li>
              ))}
            </ul>
          </Card>
        )}
        <p className="mt-6 text-sm"><a href={adminUrl} className="font-semibold text-brand-700 hover:underline">All registrants</a> — mark attendance individually or in bulk, and issue certificates.</p>
      </Container>
    </>
  )
}
