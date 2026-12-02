import { useState } from 'react'
import { Head, router } from '@inertiajs/react'
import {
  ArrowLeft, CircleAlert, ClipboardCheck, Download, FileText, Lock, Mail, Send, ShieldCheck, Upload, UserPlus,
} from 'lucide-react'
import { AppLink } from '../../../lib/links'
import { formatDate } from '../../../lib/format'
import { Button, cx } from '../../../components/ui'
import DjangoForm from '../../../components/DjangoForm'
import JournalLayout, { Deflist, JCard, JH2 } from '../../../components/journal/JournalLayout'
import { StatusPill } from '../MySubmissions'
import { toneFor } from './Dashboard'

const paras = (text) => (text || '').split(/\n{2,}/).map((p, i) => <p key={i} className="whitespace-pre-line">{p}</p>)
const post = (url, data = {}, confirm) => { if (!confirm || window.confirm(confirm)) router.post(url, data, { preserveScroll: true, forceFormData: true }) }
const linkBtn = 'inline-flex items-center justify-center gap-1.5 rounded-full px-4 py-2 text-sm font-semibold'

const REVIEW_TONE = { submitted: 'good', declined: 'closed', cancelled: 'closed' }

function Review({ r }) {
  return (
    <div className="border-t border-line py-5 first:border-t-0 first:pt-0">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <p className="font-semibold text-journal">{r.name}</p>
          <p className="text-xs text-stone-500">{r.email}{r.affiliation ? ` · ${r.affiliation}` : ''}</p>
          <p className="text-xs text-stone-500">Round {r.round} · invited {formatDate(r.invitedAt)}{r.due ? ` · due ${formatDate(r.due)}` : ''}</p>
        </div>
        <StatusPill tone={r.overdue ? 'action' : REVIEW_TONE[r.status] || 'progress'}>{r.status === 'submitted' ? 'Review submitted' : r.overdue ? 'Overdue' : r.statusLabel}</StatusPill>
      </div>
      {r.status === 'submitted' && (
        <div className="mt-3 space-y-3">
          <p className="text-sm"><strong className="text-journal">Recommendation:</strong> {r.recommendation}</p>
          <p className="flex flex-wrap gap-x-4 text-xs text-stone-500">{r.ratings.map(([k, v]) => <span key={k}>{k} {v || '—'}</span>)}</p>
          <div className="rounded-xl bg-[#f7f5f2] p-4 text-sm"><p className="mb-1 text-xs font-bold tracking-wide text-stone-500 uppercase">Comments to the author</p>{paras(r.toAuthor)}</div>
          {r.confidential && <div className="rounded-xl bg-amber-50 p-4 text-sm ring-1 ring-amber-200"><p className="mb-1 flex items-center gap-1 text-xs font-bold tracking-wide text-amber-800 uppercase"><Lock className="size-3" />Confidential — editors only</p>{paras(r.confidential)}</div>}
        </div>
      )}
      {r.status === 'declined' && r.declineReason && <p className="mt-2 text-sm text-stone-600">Reason: {r.declineReason}</p>}
      {r.open && (
        <div className="mt-3 flex flex-wrap gap-2">
          <button type="button" onClick={() => post(r.urls.resend)} className={cx(linkBtn, 'text-journal ring-1 ring-line hover:bg-white')}><Mail className="size-4" />Resend invitation</button>
          <button type="button" onClick={() => post(r.urls.remind)} className={cx(linkBtn, 'text-journal ring-1 ring-line hover:bg-white')}><Send className="size-4" />Send reminder</button>
          <button type="button" onClick={() => post(r.urls.cancel, {}, 'Cancel this review request?')} className={cx(linkBtn, 'text-red-700 hover:bg-red-50')}>Cancel</button>
        </div>
      )}
    </div>
  )
}

export default function Submission({ journal, manuscript: m, isChief, mayScreen, isScreened, undelivered, screenings, reviews, decisionForm, decisions, authors, editors, files, production: p, history, urls }) {
  const [editor, setEditor] = useState(String(editors.find((e) => e.userId === m.handlingEditorId)?.id || ''))
  return (
    <JournalLayout journal={journal}>
      <Head title={`${m.manuscriptId} — editorial`} />
      <AppLink href={urls.queue} className="inline-flex items-center gap-1 text-sm font-semibold text-stone-500 hover:text-journal-accent"><ArrowLeft className="size-4" />Back to queue</AppLink>
      <header className="mt-4 border-b border-line pb-6">
        <div className="flex flex-wrap items-center gap-3"><span className="font-mono text-xs text-stone-500">{m.manuscriptId}</span><StatusPill tone={toneFor(m.statusKey)}>{m.status}</StatusPill></div>
        <h1 className="mt-2 font-paper text-3xl leading-tight font-semibold text-journal">{m.title}</h1>
        <p className="mt-1 text-sm text-stone-500">{m.section} · round {m.round} · submitted {formatDate(m.submittedAt)}</p>
      </header>

      <div className="mt-8 grid grid-cols-[minmax(0,1fr)] gap-8 lg:grid-cols-[minmax(0,1fr)_21rem]">
        <div className="min-w-0 space-y-6">
          {undelivered.length > 0 && (
            <div role="alert" className="rounded-2xl bg-red-50 p-5 ring-1 ring-red-200">
              <h2 className="flex items-center gap-2 font-semibold text-red-900"><CircleAlert className="size-5" />Emails the author did not receive</h2>
              <ul className="mt-3 space-y-3">
                {undelivered.map((f) => (
                  <li key={f.resendUrl} className="flex flex-wrap items-center justify-between gap-3 text-sm">
                    <span><strong>{f.kind}</strong> · {formatDate(f.at)}{f.attempts > 1 ? ` · ${f.attempts} attempts` : ''}{f.error && <span className="block text-xs text-red-800">{f.error}</span>}</span>
                    <Button size="sm" variant="secondary" onClick={() => post(f.resendUrl)}>Resend</Button>
                  </li>
                ))}
              </ul>
            </div>
          )}

          {mayScreen && (
            <div className="flex flex-col gap-4 rounded-2xl bg-amber-50 p-5 ring-1 ring-amber-200 sm:flex-row sm:items-center">
              <ClipboardCheck className="size-6 shrink-0 text-amber-700" />
              <div className="flex-1"><h2 className="font-semibold text-amber-950">Awaiting administrative screening</h2><p className="text-sm text-amber-900">Check the files and confirm the manuscript is properly anonymised. Reviewers cannot be invited until this is done.</p></div>
              <AppLink href={urls.screen} className={cx(linkBtn, 'shrink-0 bg-journal text-white')}>Screen this manuscript</AppLink>
            </div>
          )}

          <JCard>
            <JH2>Abstract</JH2>
            <div className="paper-prose">{paras(m.abstract)}</div>
            {m.keywords && <p className="mt-3 text-sm text-stone-600"><strong className="text-journal">Keywords:</strong> {m.keywords}</p>}
          </JCard>

          {screenings.length > 0 && (
            <JCard>
              <JH2>Screening</JH2>
              <div className="space-y-4">
                {screenings.map((r, i) => (
                  <div key={i} className="text-sm">
                    <p className="flex flex-wrap items-center gap-2"><StatusPill tone={r.passed ? 'good' : 'action'}>{r.passed ? 'Passed' : 'Returned to author'}</StatusPill><span className="text-xs text-stone-500">Round {r.round} · {formatDate(r.at)}{r.by ? ` · ${r.by}` : ''}</span></p>
                    {r.failed.length > 0 && <ul className="mt-2 list-disc pl-5 text-stone-700">{r.failed.map((f) => <li key={f}>{f}</li>)}</ul>}
                    {r.notes && <p className="mt-2 whitespace-pre-line text-stone-700">{r.notes}</p>}
                    {r.internal && <p className="mt-2 text-xs whitespace-pre-line text-stone-500">Internal: {r.internal}</p>}
                  </div>
                ))}
              </div>
            </JCard>
          )}

          <JCard>
            <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
              <JH2 className="mb-0">Peer review</JH2>
              {isScreened && <AppLink href={urls.invite} className={cx(linkBtn, 'bg-journal text-white')}><UserPlus className="size-4" />Invite a reviewer</AppLink>}
            </div>
            {!isScreened && <p className="mb-4 rounded-xl bg-[#f7f5f2] p-3 text-sm text-stone-600">Reviewers cannot be invited until this round has passed administrative screening.</p>}
            {reviews.length ? reviews.map((r) => <Review key={r.id} r={r} />) : <p className="text-sm text-stone-500">No reviewers have been invited yet.</p>}
            {!m.enoughReviews && m.statusKey === 'under_review' && <p className="mt-4 text-xs text-stone-500">{m.reviewsRequired} review{m.reviewsRequired === 1 ? '' : 's'} expected before deciding.</p>}
          </JCard>

          <JCard className="sm:p-8">
            <JH2>Record a decision</JH2>
            {m.open ? <DjangoForm action={urls.decide} submit="Record decision and email the author" parts={[{ form: decisionForm, columns: 1 }]} />
              : <p className="text-sm text-stone-600">This manuscript is closed ({m.status}).</p>}
          </JCard>

          {decisions.map((d, i) => (
            <JCard key={i}>
              <p className="text-xs text-stone-500">Round {d.round} · {formatDate(d.at)}{d.editor ? ` · ${d.editor}` : ''}</p>
              <h3 className="mt-1 font-paper text-xl font-semibold text-journal">{d.decision}</h3>
              <div className="paper-prose mt-3">{paras(d.letter)}</div>
            </JCard>
          ))}

          <section>
            <JH2>History</JH2>
            <ol className="relative space-y-4 border-l-2 border-line pl-6">
              {history.map((e, i) => (
                <li key={i} className="relative">
                  <span aria-hidden className={cx('absolute top-1.5 -left-[1.95rem] size-3 rounded-full ring-4 ring-[#fbfaf8]', e.public ? 'bg-journal-accent' : 'bg-stone-400')} />
                  <p className="font-medium text-journal">{e.event}{!e.public && <span className="ml-2 rounded bg-stone-100 px-1.5 text-[0.65rem] font-bold text-stone-500 uppercase">internal</span>}</p>
                  <p className="text-xs text-stone-500">{formatDate(e.at, { day: 'numeric', month: 'short', year: 'numeric', hour: '2-digit', minute: '2-digit' })}{e.actor ? ` · ${e.actor}` : ''}</p>
                  {e.note && <p className="mt-1 text-sm whitespace-pre-line text-stone-600">{e.note}</p>}
                </li>
              ))}
            </ol>
          </section>
        </div>

        <aside className="space-y-5">
          {p.show && (
            <JCard>
              <h2 className="mb-3 font-semibold text-journal">Production</h2>
              {p.inProduction && (
                <div className="grid gap-2">
                  <AppLink href={urls.copyedit} className={cx(linkBtn, 'text-journal ring-1 ring-line hover:bg-[#f7f5f2]')}><Upload className="size-4" />Upload copyedited file</AppLink>
                  <AppLink href={urls.proof} className={cx(linkBtn, 'text-journal ring-1 ring-line hover:bg-[#f7f5f2]')}><Send className="size-4" />{p.latestProof ? 'Send another proof' : 'Send a proof to the author'}</AppLink>
                </div>
              )}
              {p.latestProof && (
                <div className="mt-4 rounded-xl bg-[#f7f5f2] p-3 text-sm">
                  <p><strong className="text-journal">Proof v{p.latestProof.version}</strong> — {p.latestProof.status}</p>
                  {p.latestProof.overdue ? <p className="text-red-700">Overdue</p> : p.latestProof.due && <p className="text-stone-500">Due {formatDate(p.latestProof.due)}</p>}
                  {p.latestProof.corrections && <div className="mt-2"><p className="text-xs font-bold text-stone-500 uppercase">Corrections requested</p>{paras(p.latestProof.corrections)}</div>}
                  <a href={p.latestProof.url} className="mt-2 inline-flex items-center gap-1 font-semibold text-journal-accent"><Download className="size-4" />Download proof</a>
                </div>
              )}
              {p.canPublish ? (
                <>
                  {!p.proofApproved && !p.published && <p className="mt-4 text-xs text-stone-500">The author has not approved a proof yet. You can still publish, but the proof is their only chance to catch a typesetting error before it becomes permanent.</p>}
                  <AppLink href={urls.publish} className={cx(linkBtn, 'mt-3 w-full bg-journal text-white')}>{p.published ? 'Edit the published article' : 'Publish this article'}</AppLink>
                </>
              ) : p.accepted ? <p className="mt-2 text-sm text-stone-500">Production opens once the article processing charge is paid or waived.</p>
                : <p className="mt-3 text-xs text-stone-500">The Editor-in-Chief or Managing Editor publishes the article.</p>}
            </JCard>
          )}

          <JCard>
            <h2 className="mb-3 font-semibold text-journal">Authors</h2>
            <ul className="space-y-3 text-sm">
              {authors.map((a) => (
                <li key={a.email + a.name}><p className="font-medium text-journal">{a.name}{a.corresponding && <span className="ml-2 rounded-full bg-[#f7f5f2] px-2 py-0.5 text-[0.65rem] font-bold text-stone-600">Corresponding</span>}</p>
                  <p className="text-stone-500">{a.email}</p>{a.affiliation && <p className="text-stone-500">{a.affiliation}</p>}</li>
              ))}
            </ul>
          </JCard>

          <JCard>
            <h2 className="mb-3 font-semibold text-journal">Handling editor</h2>
            {isChief ? (
              <div className="flex gap-2">
                <label htmlFor="editor" className="sr-only">Handling editor</label>
                <select id="editor" value={editor} onChange={(e) => setEditor(e.target.value)} className="min-w-0 flex-1 rounded-xl border-0 px-3 py-2 text-sm ring-1 ring-stone-300 focus:ring-2 focus:ring-journal">
                  <option value="">— Unassigned —</option>
                  {editors.map((e) => <option key={e.id} value={e.id}>{e.label}</option>)}
                </select>
                <Button size="sm" onClick={() => post(urls.assign, { editor })}>Assign</Button>
              </div>
            ) : <p className="text-sm">{m.handlingEditor || 'Unassigned'}<span className="mt-1 block text-xs text-stone-500">The Editor-in-Chief or Managing Editor assigns editors.</span></p>}
          </JCard>

          <JCard>
            <h2 className="mb-3 font-semibold text-journal">Files</h2>
            {files.map((g) => (
              <div key={g.round} className="mb-3 last:mb-0">
                <p className="text-xs font-bold text-stone-500 uppercase">Round {g.round}</p>
                <ul className="mt-1 space-y-1">{g.files.map((f) => <li key={f.url}><a href={f.url} className="flex items-center gap-2 text-sm text-journal hover:text-journal-accent"><FileText className="size-4" />{f.label}</a></li>)}</ul>
              </div>
            ))}
          </JCard>

          <JCard>
            <h2 className="mb-2 flex items-center gap-2 font-semibold text-journal"><ShieldCheck className="size-4" />Declarations</h2>
            <Deflist rows={m.declarations} />
            {m.coverLetter && <div className="mt-3 text-sm"><p className="text-xs font-bold text-stone-500 uppercase">Cover letter</p>{paras(m.coverLetter)}</div>}
          </JCard>

          {m.apc && (
            <JCard>
              <h2 className="font-semibold text-journal">Article processing charge</h2>
              <p className="mt-1 text-sm text-stone-600">{m.apc.status}{m.apc.amount ? ` — ${m.apc.amount}` : ''}</p>
              {m.apc.due && isChief && <Button size="sm" variant="secondary" className="mt-3" onClick={() => post(urls.waive, {}, 'Waive the charge for this paper?')}>Waive the charge</Button>}
            </JCard>
          )}
        </aside>
      </div>
    </JournalLayout>
  )
}
