import { Head } from '@inertiajs/react'
import { Html } from '../../components/ui'
import JournalLayout, { JCard, JTitle } from '../../components/journal/JournalLayout'

function Section({ id, title, children }) {
  return (
    <section aria-labelledby={id} className="scroll-mt-24">
      <h2 id={id} className="font-paper text-2xl font-semibold text-journal">{title}</h2>
      <div className="paper-prose mt-3">{children}</div>
    </section>
  )
}

export default function Policies({ journal, settings: s }) {
  const n = s.reviewsRequired
  return (
    <JournalLayout journal={journal}>
      <Head title={`Policies — ${journal.name}`} />
      <div className="grid grid-cols-[minmax(0,1fr)] gap-10 lg:grid-cols-[minmax(0,1fr)_16rem]">
        <div className="min-w-0 space-y-10">
          <JTitle>Policies</JTitle>
          <Section id="review" title="Peer review">
            {s.peerReviewPolicy ? <Html bare html={s.peerReviewPolicy} className="paper-prose" /> : <>
              <p>{journal.shortName} operates <strong>double-blind peer review</strong>: authors do not know who reviewed their paper, and reviewers are not told who wrote it.</p>
              <p>Every submission is first checked by the editorial office for completeness, anonymity and adherence to the author guidelines. Papers that pass are considered by an editor for scope, then sent to at least {n} independent reviewer{n === 1 ? '' : 's'}, who are asked to report within {s.reviewDays} days. Reviewers recommend acceptance, minor revisions, major revisions, or rejection, and the handling editor takes the decision.</p>
              <p>Authors receive the reviewers’ comments with the decision letter. Papers returned for revision are resubmitted with a point-by-point response and may go back to the same reviewers.</p>
            </>}
          </Section>
          <Section id="ethics" title="Publication ethics">
            {s.publicationEthics ? <Html bare html={s.publicationEthics} className="paper-prose" /> : <>
              <p>Submitting to {journal.shortName} means the work is original, has not been published before, and is not under consideration by another journal. All sources must be cited, and text taken from other work must be quoted and attributed.</p>
              <p>Everyone listed as an author must have contributed to the work and approved the submission; anyone who contributed but does not meet that bar should be acknowledged instead. Competing interests and funding must be declared. Research involving people requires ethical approval and informed consent.</p>
              <p>Where an error is found after publication we will issue a correction; where the findings are invalidated, the article will be retracted and the notice will say why.</p>
            </>}
          </Section>
          <Section id="access" title="Open access and copyright">
            {s.openAccessPolicy && <Html bare html={s.openAccessPolicy} className="paper-prose" />}
            {s.copyrightNotice && <Html bare html={s.copyrightNotice} className="paper-prose" />}
            {!s.openAccessPolicy && !s.copyrightNotice && <p>Articles in {journal.shortName} are free to read and download. Authors retain copyright in their work.</p>}
          </Section>
          {!s.apcWaived && (
            <Section id="apc" title="Article processing charge">
              <p>A charge of {s.apc} becomes payable once a paper has been accepted. There is no charge to submit, and the charge has no bearing on the editorial decision — it is raised only after acceptance.</p>
              <p>Authors who cannot meet the charge should write to the editorial office; waivers are considered case by case.</p>
            </Section>
          )}
        </div>
        <aside className="lg:sticky lg:top-24 lg:self-start">
          <JCard quiet>
            <h2 className="text-xs font-bold tracking-[0.14em] text-stone-500 uppercase">On this page</h2>
            <ul className="mt-3 space-y-2 text-sm">
              {[['review', 'Peer review'], ['ethics', 'Publication ethics'], ['access', 'Open access and copyright'], ...(s.apcWaived ? [] : [['apc', 'Article processing charge']])].map(([id, label]) => (
                <li key={id}><a href={`#${id}`} className="font-medium text-journal hover:text-journal-accent">{label}</a></li>
              ))}
            </ul>
          </JCard>
        </aside>
      </div>
    </JournalLayout>
  )
}
