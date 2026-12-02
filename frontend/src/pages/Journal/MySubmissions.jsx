import { Head, router } from '@inertiajs/react'
import { FileText, PenLine } from 'lucide-react'
import { AppLink } from '../../lib/links'
import { formatDate } from '../../lib/format'
import { cx } from '../../components/ui'
import JournalLayout, { JCard, JTitle } from '../../components/journal/JournalLayout'

export const TONES = {
  good: 'bg-emerald-50 text-emerald-800 ring-emerald-200',
  closed: 'bg-stone-100 text-stone-600 ring-stone-200',
  action: 'bg-amber-50 text-amber-900 ring-amber-200',
  progress: 'bg-sky-50 text-sky-800 ring-sky-200',
}

export function StatusPill({ tone, children }) {
  return <span className={cx('inline-flex rounded-full px-3 py-1 text-xs font-bold ring-1 ring-inset', TONES[tone])}>{children}</span>
}

export function NextAction({ action }) {
  if (!action) return null
  const cls = 'inline-flex rounded-full bg-journal px-4 py-2 text-sm font-semibold text-white hover:bg-[#1c3447]'
  return action.post
    ? <button type="button" className={cls} onClick={() => router.post(action.url)}>{action.label}</button>
    : <AppLink href={action.url} className={cls}>{action.label}</AppLink>
}

export default function MySubmissions({ journal, submissions }) {
  return (
    <JournalLayout journal={journal}>
      <Head title="My submissions" />
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div><JTitle>My submissions</JTitle><p className="mt-2 text-stone-600">Everything you have submitted to {journal.shortName}.</p></div>
        <AppLink href="/jeltan/submit/" className="inline-flex items-center gap-1.5 rounded-full bg-journal px-4 py-2 text-sm font-semibold text-white"><PenLine className="size-4" aria-hidden />Submit a new paper</AppLink>
      </div>
      <div className="mt-8 space-y-4">
        {submissions.length ? submissions.map((s) => (
          <JCard key={s.id} className="flex flex-col gap-4 sm:flex-row sm:items-center">
            <div className="min-w-0 flex-1">
              <p className="font-mono text-xs text-stone-500">{s.manuscriptId}</p>
              <AppLink href={s.url} className="mt-1 block font-paper text-xl leading-snug font-semibold text-journal hover:text-journal-accent">{s.title}</AppLink>
              <p className="mt-1 flex flex-wrap gap-x-3 text-xs text-stone-500">
                {s.section && <span>{s.section}</span>}<span>Submitted {formatDate(s.submittedAt)}</span>{s.round > 1 && <span>Round {s.round}</span>}
              </p>
            </div>
            <div className="flex flex-col items-start gap-2 sm:items-end">
              <StatusPill tone={s.tone}>{s.status}</StatusPill>
              <NextAction action={s.action} />
            </div>
          </JCard>
        )) : (
          <JCard className="py-14 text-center">
            <FileText className="mx-auto size-10 text-stone-300" aria-hidden />
            <h2 className="mt-3 font-paper text-2xl font-semibold text-journal">Nothing here yet</h2>
            <p className="mt-1 text-stone-600">You have not submitted anything to {journal.shortName}.</p>
            <AppLink href="/jeltan/submit/" className="mt-5 inline-flex rounded-full bg-journal px-4 py-2 text-sm font-semibold text-white">Submit your first paper</AppLink>
          </JCard>
        )}
      </div>
    </JournalLayout>
  )
}
