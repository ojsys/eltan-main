import { Head } from '@inertiajs/react'
import { AppLink } from '../../lib/links'
import { Html } from '../../components/ui'
import JournalLayout, { JCard, JH2, JTitle } from '../../components/journal/JournalLayout'

const NEEDS = [
  ['An anonymised manuscript', 'Review is double-blind, so this file must not identify you. Remove author names and affiliations, identifying acknowledgements, funding details that give you away, and any self-citation phrased as “as we showed in…”. The editorial office checks this before your paper goes to reviewers, and will return it to you if anything is left in.'],
  ['A separate title page', 'Title, every author, their affiliations, and which one is the corresponding author. Reviewers never see this file.'],
  ['An abstract and keywords', 'Between 50 and 250 words, and 3 to 6 keywords.'],
  ['Declarations', 'That the work is original and not under review elsewhere, any competing interests, funding, and ethical approval where people took part in the research.'],
  ['Supplementary material', 'Instruments, data or appendices, if you have any.'],
]

export default function Guidelines({ journal, settings, sections }) {
  const steps = ['Submission', 'Administrative screening', 'Editorial screening', 'Double-blind peer review', 'Decision and revisions', 'Acceptance',
    ...(settings.apcWaived ? [] : ['Article processing charge']), 'Copyediting and proofs', 'Publication']
  return (
    <JournalLayout journal={journal}>
      <Head title={`Author guidelines — ${journal.name}`} />
      <div className="grid grid-cols-[minmax(0,1fr)] gap-10 lg:grid-cols-[minmax(0,1fr)_21rem]">
        <div className="min-w-0 space-y-10">
          <JTitle>Author guidelines</JTitle>
          {settings.authorGuidelines && <Html bare html={settings.authorGuidelines} className="paper-prose" />}
          <section aria-labelledby="need">
            <JH2 id="need">What you will need</JH2>
            <ol className="space-y-5">
              {NEEDS.map(([title, body], i) => (
                <li key={title} className="flex gap-4">
                  <span className="grid size-8 shrink-0 place-items-center rounded-full bg-journal font-paper text-sm font-semibold text-white">{i + 1}</span>
                  <div><h3 className="font-semibold text-journal">{title}</h3><p className="mt-1 font-paper leading-relaxed text-stone-600">{body}</p></div>
                </li>
              ))}
            </ol>
          </section>
          {sections.length > 0 && (
            <section aria-labelledby="sections">
              <JH2 id="sections">Sections</JH2>
              <JCard>
                {sections.map((s) => (
                  <div key={s.name} className="border-t border-line py-4 first:border-t-0 first:pt-0 last:pb-0">
                    <p className="flex flex-wrap items-center gap-2 font-semibold text-journal">{s.name}
                      <span className={s.peerReviewed ? 'rounded-full bg-emerald-50 px-2 py-0.5 text-xs text-emerald-800' : 'rounded-full bg-sky-50 px-2 py-0.5 text-xs text-sky-800'}>{s.peerReviewed ? 'Peer reviewed' : 'Editor reviewed'}</span></p>
                    {s.description && <p className="mt-1 text-sm text-stone-600">{s.description}</p>}
                  </div>
                ))}
              </JCard>
            </section>
          )}
        </div>
        <aside className="space-y-5 lg:sticky lg:top-24 lg:self-start">
          <JCard dark>
            {journal.accepting ? (
              <>
                <h2 className="font-paper text-xl font-semibold">Ready to submit?</h2>
                <p className="mt-1 text-sm text-stone-300">Nothing is charged to submit.</p>
                <AppLink href="/jeltan/submit/" className="mt-4 inline-flex w-full justify-center rounded-full bg-white px-4 py-2.5 text-sm font-semibold text-journal hover:bg-brand-50">Submit a paper</AppLink>
              </>
            ) : <><h2 className="font-paper text-xl font-semibold">Submissions closed</h2><p className="mt-1 text-sm text-stone-300">{journal.closedMessage}</p></>}
          </JCard>
          <JCard>
            <h2 className="font-semibold text-journal">How your paper travels</h2>
            <ol className="mt-3 space-y-2 text-sm">
              {steps.map((s, i) => <li key={s} className="flex items-center gap-3"><span className="grid size-6 shrink-0 place-items-center rounded-full bg-[#f7f5f2] text-xs font-bold text-journal">{i + 1}</span>{s}</li>)}
            </ol>
          </JCard>
          <JCard quiet>
            <h2 className="font-semibold text-journal">Article processing charge</h2>
            <p className="mt-2 text-sm text-stone-600">{settings.apcWaived ? `There is currently no charge to publish in ${journal.shortName}.`
              : `${settings.apc}, payable only after a paper has been accepted. Nothing is charged to submit, and the charge plays no part in the editorial decision.`}</p>
          </JCard>
        </aside>
      </div>
    </JournalLayout>
  )
}
