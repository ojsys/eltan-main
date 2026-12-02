import { useMemo, useState } from 'react'
import { Head } from '@inertiajs/react'
import { Download, FileArchive, Lock, Star, X } from 'lucide-react'
import { csrfToken } from '../../lib/csrf'
import { Badge, Button, ButtonLink, Card, Container, EmptyState, Input, PageHero, cx } from '../../components/ui'

/* A native post: the answer is the file itself, which the browser saves. */
function DownloadForm({ resource, me, onDone }) {
  return (
    <form method="post" action={resource.url} onSubmit={() => setTimeout(onDone, 800)} className="mt-4 space-y-3 rounded-2xl bg-stone-50 p-4">
      <input type="hidden" name="csrfmiddlewaretoken" value={csrfToken()} />
      <p className="text-sm text-stone-600">Tell us who is downloading. We use this to see which resources teachers find useful.</p>
      <Input label="Full name" name="name" required defaultValue={me?.name || ''} autoComplete="name" />
      <Input label="Email" name="email" type="email" required defaultValue={me?.email || ''} autoComplete="email" />
      <Button type="submit" size="sm" className="w-full"><Download className="size-4" aria-hidden />Download</Button>
    </form>
  )
}

export default function List({ resources, me, urls }) {
  const [category, setCategory] = useState('')
  const [open, setOpen] = useState(null)
  const categories = useMemo(() => [...new Map(resources.map((r) => [r.categoryKey, r.category])).entries()], [resources])
  const shown = category ? resources.filter((r) => r.categoryKey === category) : resources
  const chip = (on) => cx('rounded-full px-3.5 py-1.5 text-sm font-semibold', on ? 'bg-ink text-white' : 'text-stone-600 hover:bg-white')
  return (
    <>
      <Head title="Teaching resources" />
      <PageHero eyebrow="Resources" title="Teaching resources" intro="Lesson materials, guides and tools for English language teachers, shared by ELTAN." />
      <Container className="py-10">
        {categories.length > 1 && (
          <div className="mb-8 flex flex-wrap gap-1.5">
            <button type="button" aria-pressed={!category} onClick={() => setCategory('')} className={chip(!category)}>All</button>
            {categories.map(([key, label]) => <button key={key} type="button" aria-pressed={category === key} onClick={() => setCategory(key)} className={chip(category === key)}>{label}</button>)}
          </div>
        )}
        {shown.length ? (
          <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
            {shown.map((r) => (
              <Card key={r.id} className="flex flex-col overflow-hidden">
                <div className="relative h-36 bg-gradient-to-br from-brand-100 to-amber-50">
                  {r.thumbnail ? <img src={r.thumbnail} alt="" className="size-full object-cover" /> : <FileArchive className="absolute inset-0 m-auto size-12 text-brand-400" aria-hidden />}
                  <div className="absolute top-3 left-3 flex gap-1.5"><Badge tone="neutral" className="bg-white/90">{r.category}</Badge>{r.featured && <Badge><Star className="size-3" aria-hidden />Featured</Badge>}</div>
                </div>
                <div className="flex flex-1 flex-col p-5">
                  <h2 className="font-bold">{r.title}</h2>
                  {r.description && <p className="mt-1.5 line-clamp-3 text-sm text-stone-600">{r.description}</p>}
                  <p className="mt-3 text-xs text-stone-500">{[r.size, r.downloads ? `${r.downloads} download${r.downloads === 1 ? '' : 's'}` : ''].filter(Boolean).join(' · ')}</p>
                  <div className="mt-auto pt-4">
                    {!r.canDownload ? (
                      <div className="rounded-2xl bg-stone-50 p-3 text-sm">
                        <p className="flex items-center gap-1.5 font-semibold"><Lock className="size-4 text-brand-500" aria-hidden />For ELTAN members</p>
                        <div className="mt-2 flex gap-2">{!me && <ButtonLink href={urls.login} size="sm" variant="secondary">Sign in</ButtonLink>}<ButtonLink href={urls.join} size="sm">Become a member</ButtonLink></div>
                      </div>
                    ) : open === r.id ? (
                      <>
                        <button type="button" onClick={() => setOpen(null)} className="inline-flex items-center gap-1 text-sm font-semibold text-stone-500 hover:text-ink"><X className="size-4" aria-hidden />Cancel</button>
                        <DownloadForm resource={r} me={me} onDone={() => setOpen(null)} />
                      </>
                    ) : <Button size="sm" variant="secondary" className="w-full" onClick={() => setOpen(r.id)}><Download className="size-4" aria-hidden />Download</Button>}
                  </div>
                </div>
              </Card>
            ))}
          </div>
        ) : <EmptyState icon={FileArchive} title="No resources yet">Teaching resources will be shared here.</EmptyState>}
      </Container>
    </>
  )
}
