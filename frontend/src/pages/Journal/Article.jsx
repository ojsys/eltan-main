import { useState } from 'react'
import { Head } from '@inertiajs/react'
import { BookOpen, Check, Copy, Download, Eye, Quote } from 'lucide-react'
import { AppLink } from '../../lib/links'
import { formatDate } from '../../lib/format'
import { Html, cx } from '../../components/ui'
import JournalLayout, { Deflist, JCard, JH2 } from '../../components/journal/JournalLayout'

export default function Article({ journal, article: a }) {
  const [copied, setCopied] = useState(false)
  const withAffiliation = a.authorList.filter((x) => x.affiliation)
  const marker = (author) => withAffiliation.indexOf(author) + 1
  return (
    <JournalLayout journal={journal}>
      <Head title={`${a.title} — ${journal.name}`} />
      <div className="grid grid-cols-[minmax(0,1fr)] gap-10 lg:grid-cols-[minmax(0,1fr)_19rem]">
        <article className="min-w-0">
          <header className="border-b border-line pb-8">
            {a.section && <p className="text-xs font-bold tracking-[0.14em] text-journal-accent uppercase">{a.section}</p>}
            <h1 className="mt-3 font-paper text-3xl leading-tight font-semibold tracking-tight text-balance text-journal sm:text-[2.6rem]">{a.title}</h1>
            <p className="mt-5 text-[1.05rem] text-journal">
              {a.authorList.map((author, i) => (
                <span key={`${author.name}-${i}`}>
                  {i > 0 && (i === a.authorList.length - 1 ? ' and ' : ', ')}
                  <span className="font-medium">{author.name}</span>
                  {author.affiliation && <sup className="ml-0.5 text-journal-accent">{marker(author)}</sup>}
                  {author.orcid && <a href={`https://orcid.org/${author.orcid}`} rel="noopener noreferrer" target="_blank" title={`ORCID ${author.orcid}`} className="ml-1 inline-grid size-4 place-items-center rounded-full bg-[#a6ce39] align-middle text-[0.5rem] font-bold text-white">iD</a>}
                </span>
              ))}
            </p>
            {withAffiliation.length > 0 && (
              <ol className="mt-3 space-y-0.5 text-sm text-stone-500">
                {withAffiliation.map((author, i) => <li key={`${author.name}-aff`}><sup className="mr-1 text-journal-accent">{i + 1}</sup>{author.affiliation}{author.country ? `, ${author.country}` : ''}</li>)}
              </ol>
            )}
            <p className="mt-4 flex flex-wrap gap-x-4 gap-y-1 text-xs text-stone-500">
              <span>{a.issue || 'Online first'}</span>
              {a.pages && <span>pp. {a.pages}</span>}
              {a.publishedAt && <span>Published {formatDate(a.publishedAt, { day: 'numeric', month: 'long', year: 'numeric' })}</span>}
              {a.doi && <span>DOI {a.doi}</span>}
            </p>
          </header>

          <section aria-labelledby="abstract-heading" className="mt-8">
            <JH2 id="abstract-heading">Abstract</JH2>
            <div className="paper-prose">{a.abstract.split(/\n{2,}/).map((p, i) => <p key={i} className="whitespace-pre-line">{p}</p>)}</div>
            {a.keywords.length > 0 && (
              <div className="mt-4 flex flex-wrap gap-2">
                {a.keywords.map((k) => <AppLink key={k} href={`/jeltan/search/?q=${encodeURIComponent(k)}`} className="rounded-full bg-[#f7f5f2] px-3 py-1 text-sm text-journal ring-1 ring-line hover:ring-journal-accent">{k}</AppLink>)}
              </div>
            )}
          </section>

          {a.bodyHtml && (
            <section aria-labelledby="fulltext-heading" className="mt-12">
              <JH2 id="fulltext-heading">Full text</JH2>
              {a.outline.length > 0 && (
                <nav aria-labelledby="contents-heading" className="mb-8 rounded-2xl bg-[#f7f5f2] p-5">
                  <p id="contents-heading" className="mb-2 flex items-center gap-2 text-sm font-semibold text-journal"><BookOpen className="size-4" aria-hidden />Contents</p>
                  <ol className="space-y-1 text-sm">
                    {a.outline.map((h, i) => (
                      <li key={i} className={cx(h.level > 1 && 'pl-4 text-[0.84rem]', h.level > 2 && 'pl-8')}>
                        {h.anchor ? <a href={`#${h.anchor}`} className="text-stone-700 hover:text-journal-accent hover:underline">{h.text}</a> : h.text}
                      </li>
                    ))}
                  </ol>
                </nav>
              )}
              <Html bare html={a.bodyHtml} className="paper-prose paper-body" />
            </section>
          )}

          <section aria-labelledby="cite-heading" className="mt-12 rounded-2xl bg-white p-6 ring-1 ring-line">
            <h2 id="cite-heading" className="flex items-center gap-2 font-semibold text-journal"><Quote className="size-4 text-journal-accent" aria-hidden />How to cite this article</h2>
            <p className="mt-3 font-paper leading-relaxed text-stone-700">{a.citation}</p>
            <div className="mt-4 flex flex-wrap gap-2 text-sm">
              <button type="button" onClick={async () => { try { await navigator.clipboard.writeText(a.citation); setCopied(true); setTimeout(() => setCopied(false), 1800) } catch { /* ignore */ } }}
                className="inline-flex items-center gap-1.5 rounded-full px-3.5 py-1.5 font-semibold text-journal ring-1 ring-line hover:bg-[#f7f5f2]">{copied ? <><Check className="size-4" />Copied</> : <><Copy className="size-4" />Copy</>}</button>
              <a href={a.bibUrl} className="rounded-full px-3.5 py-1.5 font-semibold text-journal ring-1 ring-line hover:bg-[#f7f5f2]">BibTeX</a>
              <a href={a.risUrl} className="rounded-full px-3.5 py-1.5 font-semibold text-journal ring-1 ring-line hover:bg-[#f7f5f2]">RIS — EndNote, Zotero</a>
            </div>
          </section>
          {a.issueUrl && <AppLink href={a.issueUrl} className="mt-8 inline-block text-sm font-semibold text-journal-accent hover:underline">← All articles in {a.issue}</AppLink>}
        </article>

        <aside className="space-y-5 lg:sticky lg:top-24 lg:self-start">
          {a.pdfUrl && (
            <JCard dark>
              <a href={a.pdfUrl} className="inline-flex w-full items-center justify-center gap-2 rounded-full bg-white px-4 py-2.5 text-sm font-semibold text-journal hover:bg-brand-50"><Download className="size-4" aria-hidden />Download the full text (PDF)</a>
              {a.isTypeset && <p className="mt-3 text-center text-xs text-stone-300">Typeset in the {journal.shortName} template</p>}
              <div className="mt-4 grid grid-cols-2 gap-2 text-center">
                <div className="rounded-xl bg-white/10 py-2"><p className="text-lg font-bold">{a.views}</p><p className="flex items-center justify-center gap-1 text-xs text-stone-300"><Eye className="size-3" aria-hidden />Views</p></div>
                <div className="rounded-xl bg-white/10 py-2"><p className="text-lg font-bold">{a.downloads}</p><p className="flex items-center justify-center gap-1 text-xs text-stone-300"><Download className="size-3" aria-hidden />Downloads</p></div>
              </div>
            </JCard>
          )}
          <JCard>
            <h2 className="mb-2 font-semibold text-journal">Article details</h2>
            <Deflist rows={[
              a.issue && a.issueUrl && ['Issue', <AppLink href={a.issueUrl} className="underline">{a.issue}</AppLink>],
              a.section && ['Section', a.section], a.pages && ['Pages', a.pages],
              a.publishedAt && ['Published', formatDate(a.publishedAt)], a.doi && ['DOI', a.doi],
              ['Licence', a.licence], ['Peer review', a.reviewedHere ? 'Double-blind' : 'Reviewed before publication'],
            ]} />
          </JCard>
          <JCard quiet>
            <h2 className="font-semibold text-journal">Publish in {journal.shortName}</h2>
            <p className="mt-2 text-sm text-stone-600">{journal.shortName} welcomes submissions from ELTAN members and the wider public.</p>
            <AppLink href="/jeltan/author-guidelines/" className="mt-3 inline-block text-sm font-semibold text-journal-accent hover:underline">Author guidelines →</AppLink>
          </JCard>
        </aside>
      </div>
    </JournalLayout>
  )
}
