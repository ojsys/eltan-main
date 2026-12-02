import { Head } from '@inertiajs/react'
import { Download, FileText } from 'lucide-react'
import { AppLink } from '../../lib/links'
import { formatDate } from '../../lib/format'
import DjangoForm from '../../components/DjangoForm'
import JournalLayout, { JCard, JTitle } from '../../components/journal/JournalLayout'

/* An author's form about one manuscript: a revision, a correction, a proof response. */
export default function AuthorForm({ journal, heading, intro, submit, action, submission, form, notes, proof }) {
  return (
    <JournalLayout journal={journal}>
      <Head title={heading} />
      <div className="mx-auto max-w-3xl">
        <AppLink href={submission.url} className="font-mono text-xs text-stone-500 hover:text-journal-accent">← {submission.manuscriptId}</AppLink>
        <JTitle className="mt-2">{heading}</JTitle>
        <p className="mt-2 font-paper text-lg text-stone-600 italic">{submission.title}</p>
        <div className="mt-4 space-y-2 text-stone-600">{intro.map((p) => <p key={p}>{p}</p>)}</div>

        {notes && (notes.items.length > 0 || notes.text) && (
          <JCard className="mt-6 bg-amber-50 ring-amber-200">
            <h2 className="font-semibold text-amber-950">{notes.title}</h2>
            {notes.items.length > 0 && <ul className="mt-2 list-disc space-y-1 pl-5 text-sm text-amber-900">{notes.items.map((i) => <li key={i}>{i}</li>)}</ul>}
            {notes.text && <div className="mt-3 text-sm whitespace-pre-line text-amber-950"><p className="font-semibold">Notes from the editorial office</p>{notes.text}</div>}
          </JCard>
        )}

        {proof && (
          <JCard className="mt-6">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <p className="font-semibold text-journal">Proof version {proof.version}</p>
                {proof.due && <p className="text-sm text-stone-500">Corrections due by {formatDate(proof.due, { day: 'numeric', month: 'long', year: 'numeric' })}</p>}
              </div>
              <a href={proof.url} className="inline-flex items-center gap-1.5 rounded-full bg-journal px-4 py-2 text-sm font-semibold text-white"><Download className="size-4" aria-hidden />Download the proof</a>
            </div>
            {proof.note && <div className="mt-4 rounded-xl bg-[#f7f5f2] p-4 text-sm whitespace-pre-line"><p className="font-semibold text-journal">Note from the production team</p>{proof.note}</div>}
          </JCard>
        )}

        <JCard className="mt-6 sm:p-8">
          <DjangoForm action={action} submit={submit} parts={[{ form, columns: 1 }]}
            secondary={<AppLink href={submission.url} className="rounded-full px-4 py-2 text-sm font-semibold text-stone-600 hover:bg-stone-100">Cancel</AppLink>} />
        </JCard>

        {proof?.earlier?.length > 0 && (
          <JCard quiet className="mt-6">
            <h2 className="font-semibold text-journal">Earlier proofs</h2>
            <ul className="mt-2 space-y-1.5 text-sm">
              {proof.earlier.map((p) => <li key={p.url}><a href={p.url} className="inline-flex items-center gap-2 text-journal hover:underline"><FileText className="size-4" aria-hidden />Version {p.version} — {p.status}, sent {formatDate(p.sentAt)}</a></li>)}
            </ul>
          </JCard>
        )}
      </div>
    </JournalLayout>
  )
}
