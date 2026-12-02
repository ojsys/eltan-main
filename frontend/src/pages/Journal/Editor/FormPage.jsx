import { Head } from '@inertiajs/react'
import { FileText } from 'lucide-react'
import { AppLink } from '../../../lib/links'
import DjangoForm from '../../../components/DjangoForm'
import JournalLayout, { JCard, JTitle } from '../../../components/journal/JournalLayout'

/* A form about one manuscript, or an issue or article: screening, proofs, publishing, editing. */
export default function FormPage({ journal, manuscript, heading, intro, action, submit, parts, side, back }) {
  return (
    <JournalLayout journal={journal}>
      <Head title={heading} />
      <div className={side.length ? 'grid grid-cols-[minmax(0,1fr)] gap-8 lg:grid-cols-[minmax(0,1fr)_18rem]' : 'mx-auto max-w-3xl'}>
        <div className="min-w-0">
          {manuscript && <AppLink href={manuscript.url} className="font-mono text-xs text-stone-500 hover:text-journal-accent">← {manuscript.manuscriptId}</AppLink>}
          <JTitle className="mt-2">{heading}</JTitle>
          {manuscript && <p className="mt-2 font-paper text-lg text-stone-600 italic">{manuscript.title}</p>}
          {intro.length > 0 && <div className="mt-4 space-y-2 text-stone-600">{intro.map((p) => <p key={p}>{p}</p>)}</div>}
          <JCard className="mt-6 sm:p-8">
            <DjangoForm action={action} submit={submit} parts={parts}
              secondary={<AppLink href={back} className="rounded-full px-4 py-2 text-sm font-semibold text-stone-600 hover:bg-stone-100">Cancel</AppLink>} />
          </JCard>
        </div>
        {side.length > 0 && (
          <aside className="space-y-4 lg:sticky lg:top-24 lg:self-start">
            {side.map((block) => (
              <JCard key={block.title}>
                <h2 className="font-semibold text-journal">{block.title}</h2>
                {block.links && (block.links.length ? (
                  <ul className="mt-3 space-y-2">{block.links.map((l) => <li key={l.url}><a href={l.url} className="flex items-center gap-2 text-sm font-medium text-journal hover:text-journal-accent"><FileText className="size-4" aria-hidden />{l.label}</a></li>)}</ul>
                ) : <p className="mt-2 text-sm text-red-700">{block.empty}</p>)}
                {block.items && (block.items.length ? <ul className="mt-3 space-y-2 text-sm text-stone-600">{block.items.map((t) => <li key={t}>{t}</li>)}</ul> : <p className="mt-2 text-sm text-stone-500">None yet.</p>)}
              </JCard>
            ))}
          </aside>
        )}
      </div>
    </JournalLayout>
  )
}
