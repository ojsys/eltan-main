import { useState } from 'react'
import { Head, router } from '@inertiajs/react'
import { CircleCheck, Clock, FileText, Lock, TriangleAlert } from 'lucide-react'
import { formatDate } from '../../lib/format'
import { Button } from '../../components/ui'
import DjangoForm from '../../components/DjangoForm'
import JournalLayout, { JCard, JH2, JTitle } from '../../components/journal/JournalLayout'

const LONG = { day: 'numeric', month: 'long', year: 'numeric' }

function Manuscript({ m }) {
  return (
    <JCard>
      <p className="font-mono text-xs text-stone-500">{m.id}{m.section ? ` · ${m.section}` : ''}</p>
      <h2 className="mt-1 font-paper text-2xl leading-snug font-semibold text-journal">{m.title}</h2>
      <JH2 className="mt-5">Abstract</JH2>
      <p className="paper-prose -mt-2 whitespace-pre-line">{m.abstract}</p>
      {m.keywords && <p className="mt-3 text-sm text-stone-500"><strong className="text-journal">Keywords:</strong> {m.keywords}</p>}
    </JCard>
  )
}

export default function Review({ journal, state, reviewer, contact, manuscript, dueDate, overdue, respondUrl, formUrl, reason, recommendation, completedAt, justSubmitted, form, files }) {
  const [why, setWhy] = useState('')
  return (
    <JournalLayout journal={journal}>
      <Head title="Peer review" />
      <div className="mx-auto max-w-4xl">
        {state === 'closed' && (
          <JCard className="py-12 text-center">
            <Lock className="mx-auto size-9 text-stone-300" aria-hidden />
            <h1 className="mt-3 font-paper text-2xl font-semibold text-journal">This review is closed</h1>
            <p className="mt-2 text-stone-600">{reason}</p>
            {contact && <p className="mt-4 text-sm text-stone-500">If you think this is a mistake, please contact the editorial office at <a href={`mailto:${contact}`} className="underline">{contact}</a>.</p>}
          </JCard>
        )}

        {state === 'done' && (
          <JCard className="py-12 text-center">
            <CircleCheck className="mx-auto size-10 text-emerald-600" aria-hidden />
            <p className="mt-3 text-xs font-bold tracking-[0.14em] text-emerald-700 uppercase">Thank you</p>
            <h1 className="mt-1 font-paper text-2xl font-semibold text-journal">Your review has been received</h1>
            <p className="mx-auto mt-3 max-w-lg text-stone-600">Your report on “{manuscript.title}” is with the handling editor. Peer review is unpaid work that the whole field depends on, and we are grateful for the time you gave it.</p>
            <dl className="mx-auto mt-6 grid max-w-md grid-cols-3 gap-4 text-sm">
              <div><dt className="text-stone-500">Manuscript</dt><dd className="font-mono font-semibold">{manuscript.id}</dd></div>
              <div><dt className="text-stone-500">Your recommendation</dt><dd className="font-semibold">{recommendation}</dd></div>
              <div><dt className="text-stone-500">Submitted</dt><dd className="font-semibold">{completedAt ? formatDate(completedAt) : '—'}</dd></div>
            </dl>
            {justSubmitted && null}
          </JCard>
        )}

        {state === 'invited' && (
          <div className="space-y-6">
            <div>
              <p className="text-xs font-bold tracking-[0.14em] text-journal-accent uppercase">Invitation to review</p>
              <JTitle className="mt-2">Would you review this manuscript?</JTitle>
              <p className="mt-3 text-stone-600">Dear {reviewer}, you have been invited to review the following manuscript for {journal.name}.</p>
            </div>
            <Manuscript m={manuscript} />
            <JCard quiet>
              <p className="text-sm text-stone-700">This review is <strong>double-blind</strong>. The manuscript has been anonymised, and your identity is not disclosed to the authors.
                {dueDate && <> If you accept, we ask for your report by <strong>{formatDate(dueDate, LONG)}</strong>.</>}</p>
            </JCard>
            <JCard>
              <h2 className="font-semibold text-journal">Are you able to review it?</h2>
              <Button className="mt-4 bg-journal shadow-none hover:bg-[#1c3447]" onClick={() => router.post(respondUrl, { answer: 'accept' }, { forceFormData: true })}>Accept and start the review</Button>
              <div className="mt-6 border-t border-line pt-5">
                <label htmlFor="reason" className="text-sm font-semibold">Unable to review? Tell us why (optional)</label>
                <textarea id="reason" rows={2} value={why} onChange={(e) => setWhy(e.target.value)} placeholder="e.g. outside my area, or no time this month"
                  className="mt-2 block w-full rounded-xl border-0 px-3.5 py-2.5 ring-1 ring-stone-300 focus:ring-2 focus:ring-brand-500 focus:outline-none" />
                <Button variant="secondary" size="sm" className="mt-3" onClick={() => router.post(respondUrl, { answer: 'decline', reason: why }, { forceFormData: true })}>Decline the invitation</Button>
              </div>
            </JCard>
          </div>
        )}

        {state === 'form' && (
          <div className="grid grid-cols-[minmax(0,1fr)] gap-8 lg:grid-cols-[minmax(0,1fr)_17rem]">
            <div className="min-w-0 space-y-6">
              <div className="flex flex-wrap items-center gap-2">
                {dueDate && <span className={`inline-flex items-center gap-1.5 rounded-full px-3 py-1 text-xs font-bold ${overdue ? 'bg-red-50 text-red-800' : 'bg-sky-50 text-sky-800'}`}>{overdue ? <TriangleAlert className="size-3.5" /> : <Clock className="size-3.5" />}{overdue ? 'Overdue' : 'Review due'} {formatDate(dueDate, LONG)}</span>}
              </div>
              <Manuscript m={manuscript} />
              <JCard className="sm:p-8">
                <h2 className="font-paper text-2xl font-semibold text-journal">Your report</h2>
                <p className="mt-2 mb-6 text-sm text-stone-600">Comments to the author are passed on word for word, without your name. Confidential comments are read by the editors only and are never shown to the author.</p>
                <DjangoForm action={formUrl} submit="Submit my review" parts={[{ form, columns: 1 }]} confirm="Submit your review? Once submitted, it cannot be edited." />
                <p className="mt-4 text-xs text-stone-500">Once submitted, a review cannot be edited. Contact the editorial office if you need to change something.</p>
              </JCard>
            </div>
            <aside className="lg:sticky lg:top-24 lg:self-start">
              <JCard>
                <h2 className="font-semibold text-journal">The manuscript</h2>
                <p className="mt-1 text-xs text-stone-500">Anonymised for double-blind review. The title page, which names the authors, is not part of this review.</p>
                <ul className="mt-4 space-y-2">
                  {files.map((f) => <li key={f.url}><a href={f.url} className="flex items-center gap-2 rounded-xl px-3 py-2 text-sm font-semibold text-journal ring-1 ring-line hover:bg-[#f7f5f2]"><FileText className="size-4" aria-hidden />{f.label}<span className="ml-auto text-xs font-normal text-stone-500">R{f.round}</span></a></li>)}
                </ul>
              </JCard>
            </aside>
          </div>
        )}
      </div>
    </JournalLayout>
  )
}
