import { Head, router } from '@inertiajs/react'
import { CircleAlert, FileText, Info } from 'lucide-react'
import { Button, Html, cx } from '../../../components/ui'
import { AppLink } from '../../../lib/links'
import DjangoForm from '../../../components/DjangoForm'
import JournalLayout, { JCard, JTitle } from '../../../components/journal/JournalLayout'

/* A form about one manuscript, or an issue or article: screening, proofs, publishing, editing. */
export default function FormPage({ journal, manuscript, heading, intro, action, submit, parts, side, back, eyebrow, notices = [], alternate, preview }) {
  return (
    <JournalLayout journal={journal}>
      <Head title={heading} />
      <div className={side.length ? 'grid grid-cols-[minmax(0,1fr)] gap-8 lg:grid-cols-[minmax(0,1fr)_18rem]' : 'mx-auto max-w-3xl'}>
        <div className="min-w-0">
          {manuscript ? <AppLink href={manuscript.url} className="font-mono text-xs text-stone-500 hover:text-journal-accent">← {manuscript.manuscriptId}</AppLink>
            : <AppLink href={back} className="text-xs font-bold tracking-[0.14em] text-journal-accent uppercase hover:underline">← {eyebrow || 'Back'}</AppLink>}
          <JTitle className="mt-2">{heading}</JTitle>
          {manuscript && <p className="mt-2 font-paper text-lg text-stone-600 italic">{manuscript.title}</p>}
          {intro.length > 0 && <div className="mt-4 space-y-2 text-stone-600">{intro.map((p) => <p key={p}>{p}</p>)}</div>}
          {notices.map((n) => (
            <div key={n.title} className={cx('mt-5 flex gap-3 rounded-2xl p-4 ring-1', n.tone === 'warn' ? 'bg-amber-50 ring-amber-200' : 'bg-sky-50 ring-sky-200')}>
              {n.tone === 'warn' ? <CircleAlert className="size-5 shrink-0 text-amber-700" /> : <Info className="size-5 shrink-0 text-sky-700" />}
              <div className="text-sm"><p className="font-semibold">{n.url ? <AppLink href={n.url} className="underline">{n.title}</AppLink> : n.title}</p>{n.body && <p className="mt-0.5 text-stone-700">{n.body}</p>}</div>
            </div>
          ))}
          <JCard className="mt-6 sm:p-8">
            <DjangoForm action={action} submit={submit} parts={parts} alternate={alternate}
              secondary={<AppLink href={back} className="rounded-full px-4 py-2 text-sm font-semibold text-stone-600 hover:bg-stone-100">Cancel</AppLink>} />
          </JCard>
          {preview && (
            <JCard className="mt-6 sm:p-8">
              <h2 className="font-paper text-2xl font-semibold text-journal">{preview.title}</h2>
              {preview.intro && <p className="mt-1 text-sm text-stone-500">{preview.intro}</p>}
              {preview.html && <Html bare html={preview.html} className="paper-prose paper-body mt-6" />}
            </JCard>
          )}
        </div>
        {side.length > 0 && (
          <aside className="space-y-4 lg:sticky lg:top-24 lg:self-start">
            {side.map((block) => (
              <JCard key={block.title}>
                <h2 className="font-semibold text-journal">{block.title}</h2>
                {block.links && (block.links.length ? (
                  <ul className="mt-3 space-y-2">{block.links.map((l) => <li key={l.url}><a href={l.url} className="flex items-center gap-2 text-sm font-medium text-journal hover:text-journal-accent"><FileText className="size-4" aria-hidden />{l.label}</a></li>)}</ul>
                ) : <p className="mt-2 text-sm text-red-700">{block.empty}</p>)}
                {block.items && (block.items.length ? <ul className="mt-3 space-y-2 text-sm text-stone-600">{block.items.map((t) => <li key={t}>{t}</li>)}</ul> : !block.text && <p className="mt-2 text-sm text-stone-500">None yet.</p>)}
                {block.text && <p className="mt-3 text-xs text-stone-500">{block.text}</p>}
                {block.post && (
                  <Button size="sm" variant={block.post.danger ? 'ghost' : 'secondary'} className={cx('mt-3', block.post.danger && 'text-red-700 hover:bg-red-50')}
                    onClick={() => (!block.post.confirm || window.confirm(block.post.confirm)) && router.post(block.post.url, block.post.data || {}, { preserveScroll: true, forceFormData: true })}>
                    {block.post.label}
                  </Button>
                )}
              </JCard>
            ))}
          </aside>
        )}
      </div>
    </JournalLayout>
  )
}
