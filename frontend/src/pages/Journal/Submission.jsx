import { Head, router } from '@inertiajs/react'
import { CreditCard, FileText, PenLine, RotateCcw, ScrollText } from 'lucide-react'
import { AppLink } from '../../lib/links'
import { formatDate } from '../../lib/format'
import JournalLayout, { Deflist, JCard, JH2 } from '../../components/journal/JournalLayout'
import { StatusPill } from './MySubmissions'

function Callout({ icon: Icon, title, children, action }) {
  return (
    <div className="flex flex-col gap-4 rounded-2xl bg-amber-50 p-5 ring-1 ring-amber-200 sm:flex-row sm:items-center">
      <Icon className="size-6 shrink-0 text-amber-700" aria-hidden />
      <div className="flex-1"><h2 className="font-semibold text-amber-950">{title}</h2><div className="mt-1 text-sm text-amber-900">{children}</div></div>
      {action}
    </div>
  )
}

const btn = 'inline-flex shrink-0 rounded-full bg-journal px-4 py-2 text-sm font-semibold text-white hover:bg-[#1c3447]'
const paras = (text) => (text || '').split(/\n{2,}/).map((p, i) => <p key={i} className="whitespace-pre-line">{p}</p>)

export default function Submission({ journal, submission: s, decisions, reviews, history, files }) {
  return (
    <JournalLayout journal={journal}>
      <Head title={s.title} />
      <header className="border-b border-line pb-6">
        <p className="font-mono text-xs text-stone-500">{s.manuscriptId}</p>
        <h1 className="mt-2 font-paper text-3xl leading-tight font-semibold text-journal">{s.title}</h1>
        <p className="mt-2 text-stone-600">{s.authors}</p>
        <div className="mt-3 flex flex-wrap items-center gap-3 text-xs text-stone-500">
          <StatusPill tone={s.tone}>{s.status}</StatusPill>
          {s.section && <span>{s.section}</span>}<span>Round {s.round}</span><span>Submitted {formatDate(s.submittedAt)}</span>
        </div>
      </header>

      <div className="mt-6 space-y-3">
        {s.awaitingAuthor && <Callout icon={PenLine} title="Revisions have been requested" action={<AppLink href={s.urls.revise} className={btn}>Upload my revision</AppLink>}>Upload your revised manuscript together with a point-by-point response to the reviewers.</Callout>}
        {s.needsCorrection && <Callout icon={RotateCcw} title="Returned for correction" action={<AppLink href={s.urls.resubmit} className={btn}>See what to correct</AppLink>}>Your manuscript has <strong>not</strong> been rejected. The editorial office found a few things to put right before it goes to the editors.</Callout>}
        {s.awaitingProof && <Callout icon={ScrollText} title="Your proof is ready for approval" action={<AppLink href={s.urls.proof} className={btn}>Review the proof</AppLink>}>This is the last point at which an error can be corrected before publication.{s.proofDue && <> Corrections are due by {formatDate(s.proofDue, { day: 'numeric', month: 'long', year: 'numeric' })}.</>}</Callout>}
        {s.apcDue && <Callout icon={CreditCard} title="Article processing charge" action={<button type="button" className={btn} onClick={() => router.post(s.urls.pay)}>Pay now</button>}>Your paper has been accepted. The charge of {s.apc} is payable before it goes into production.</Callout>}
      </div>

      <div className="mt-8 grid grid-cols-[minmax(0,1fr)] gap-10 lg:grid-cols-[minmax(0,1fr)_19rem]">
        <div className="min-w-0 space-y-8">
          {decisions.map((d, i) => (
            <JCard key={i}>
              <p className="text-xs font-bold tracking-[0.14em] text-journal-accent uppercase">Decision · round {d.round}</p>
              <h2 className="mt-1 font-paper text-2xl font-semibold text-journal">{d.decision}</h2>
              <p className="text-xs text-stone-500">{formatDate(d.decidedAt, { day: 'numeric', month: 'long', year: 'numeric' })}</p>
              <div className="paper-prose mt-4">{paras(d.letter)}</div>
            </JCard>
          ))}
          {reviews.length > 0 && (
            <section>
              <JH2>Reviewers’ comments</JH2>
              <p className="-mt-2 mb-4 text-sm text-stone-500">Reviews are anonymous — reviewers are identified by number only.</p>
              <div className="space-y-4">
                {reviews.map((r, i) => (
                  <JCard key={i}>
                    <p className="font-semibold text-journal">Reviewer {i + 1}</p>
                    <p className="text-sm text-stone-500">Recommendation: {r.recommendation}</p>
                    <div className="paper-prose mt-3">{paras(r.comments)}</div>
                  </JCard>
                ))}
              </div>
            </section>
          )}
          <section>
            <JH2>History</JH2>
            <ol className="relative space-y-5 border-l-2 border-line pl-6">
              {history.map((e, i) => (
                <li key={i} className="relative">
                  <span aria-hidden className="absolute top-1.5 -left-[1.95rem] size-3 rounded-full bg-journal-accent ring-4 ring-[#fbfaf8]" />
                  <p className="font-medium text-journal">{e.event}</p>
                  <p className="text-xs text-stone-500">{formatDate(e.at, { day: 'numeric', month: 'long', year: 'numeric' })}</p>
                  {e.note && <p className="mt-1 text-sm whitespace-pre-line text-stone-600">{e.note}</p>}
                </li>
              ))}
            </ol>
          </section>
        </div>
        <aside className="space-y-5">
          <JCard>
            <h2 className="mb-3 font-semibold text-journal">Your files</h2>
            <ul className="space-y-3">
              {files.map((f) => (
                <li key={f.url}><a href={f.url} className="flex items-start gap-2 text-sm font-medium text-journal hover:text-journal-accent"><FileText className="mt-0.5 size-4 shrink-0" aria-hidden /><span>{f.label}<span className="block text-xs font-normal text-stone-500">Round {f.round} · {formatDate(f.uploadedAt)}</span></span></a></li>
              ))}
            </ul>
          </JCard>
          <JCard>
            <h2 className="mb-2 font-semibold text-journal">Details</h2>
            <Deflist rows={[['Submitted', formatDate(s.submittedAt)], s.section && ['Section', s.section], ['Round', s.round], s.apcStatus && ['Charge', s.apcStatus]]} />
          </JCard>
          {s.canWithdraw && (
            <button type="button" onClick={() => window.confirm('Withdraw this manuscript? This cannot be undone.') && router.post(s.urls.withdraw)}
              className="w-full rounded-full px-4 py-2 text-sm font-semibold text-red-700 ring-1 ring-red-200 hover:bg-red-50">Withdraw this submission</button>
          )}
        </aside>
      </div>
    </JournalLayout>
  )
}
