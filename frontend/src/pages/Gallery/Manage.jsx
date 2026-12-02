import { useEffect, useRef, useState } from 'react'
import { Head, router } from '@inertiajs/react'
import { ArrowDown, ArrowUp, ExternalLink, Globe, GripVertical, ImagePlus, Save, Settings2, Star, Trash2 } from 'lucide-react'
import { csrfToken } from '../../lib/csrf'
import { AppLink } from '../../lib/links'
import { Alert, Button, ButtonLink, Card, Container, Eyebrow, cx } from '../../components/ui'

/* One request per file, so a big batch shows progress and one bad file does not sink the rest. */
async function uploadOne(url, file) {
  const body = new FormData()
  body.append('images', file)
  const response = await fetch(url, { method: 'POST', body, credentials: 'same-origin', headers: { Accept: 'application/json', 'X-CSRFToken': csrfToken() } })
  const json = await response.json().catch(() => ({ errors: [`${file.name}: the upload failed.`] }))
  return json.errors || []
}

export default function Manage({ album, photos: initial, urls }) {
  const [photos, setPhotos] = useState(initial)
  const [cover, setCover] = useState(album.coverId)
  const [doomed, setDoomed] = useState(new Set())
  const [progress, setProgress] = useState(null)
  const [errors, setErrors] = useState([])
  const [dirty, setDirty] = useState(false)
  const [busy, setBusy] = useState(false)
  const dragged = useRef(null)
  const fileInput = useRef(null)

  // Fresh props after an upload or save replace the working copy.
  useEffect(() => { setPhotos(initial); setCover(album.coverId); setDoomed(new Set()); setDirty(false) }, [initial, album.coverId])

  const change = (fn) => { fn(); setDirty(true) }
  const move = (from, to) => change(() => setPhotos((list) => {
    if (to < 0 || to >= list.length) return list
    const next = [...list]; const [item] = next.splice(from, 1); next.splice(to, 0, item); return next
  }))
  const caption = (id, value) => change(() => setPhotos((list) => list.map((p) => (p.id === id ? { ...p, caption: value } : p))))
  const toggleDelete = (id) => change(() => setDoomed((set) => { const next = new Set(set); next.has(id) ? next.delete(id) : next.add(id); return next }))

  const upload = async (files) => {
    const list = [...files]
    if (!list.length) return
    setErrors([])
    const failed = []
    for (let i = 0; i < list.length; i += 1) {
      setProgress({ done: i, total: list.length })
      failed.push(...await uploadOne(urls.upload, list[i]))
    }
    setProgress(null)
    setErrors(failed)
    if (fileInput.current) fileInput.current.value = ''
    router.reload({ only: ['photos', 'album'] })
  }

  const save = (publish) => {
    if (doomed.size && !window.confirm(`Delete ${doomed.size} photo${doomed.size === 1 ? '' : 's'}? This cannot be undone.`)) return
    const data = new FormData()
    photos.forEach((p) => { data.append('order', p.id); data.append(`caption-${p.id}`, p.caption || '') })
    if (cover) data.append('cover', cover)
    doomed.forEach((id) => data.append('delete', id))
    if (publish !== undefined) data.append('publish', publish)
    router.post(urls.save, data, { preserveScroll: true, onStart: () => setBusy(true), onFinish: () => setBusy(false) })
  }

  return (
    <>
      <Head title={`Manage ${album.title}`} />
      <Container className="py-10">
        <Eyebrow className="mb-2"><AppLink href={urls.index} className="hover:underline">Gallery</AppLink> · Manage</Eyebrow>
        <div className="flex flex-wrap items-end justify-between gap-4">
          <div>
            <h1 className="text-3xl font-extrabold tracking-tight">{album.title}</h1>
            <p className="mt-1 text-stone-600">{photos.length} photo{photos.length === 1 ? '' : 's'} · {album.published ? 'published' : 'not published'}</p>
          </div>
          <div className="flex flex-wrap gap-2">
            <ButtonLink href={album.url} variant="secondary" size="sm"><ExternalLink className="size-4" aria-hidden />View album</ButtonLink>
            <ButtonLink href={album.adminUrl} variant="secondary" size="sm"><Settings2 className="size-4" aria-hidden />Details and layout</ButtonLink>
          </div>
        </div>

        <Card className="mt-6 p-5"
          onDragOver={(e) => { if (e.dataTransfer.types.includes('Files')) e.preventDefault() }}
          onDrop={(e) => { if (e.dataTransfer.files.length) { e.preventDefault(); upload(e.dataTransfer.files) } }}>
          <label className="flex cursor-pointer flex-col items-center gap-2 rounded-2xl border-2 border-dashed border-stone-300 px-6 py-8 text-center hover:border-brand-400 hover:bg-brand-50/40">
            <ImagePlus className="size-8 text-brand-500" aria-hidden />
            <span className="font-semibold">{progress ? `Uploading ${progress.done + 1} of ${progress.total}…` : 'Add photos'}</span>
            <span className="text-sm text-stone-500">Drop them here or choose files. JPEG, PNG or WebP. They are resized and their location data removed.</span>
            <input ref={fileInput} type="file" accept="image/jpeg,image/png,image/webp" multiple className="sr-only" disabled={!!progress} onChange={(e) => upload(e.target.files)} />
          </label>
          {progress && <div className="mt-3 h-2 overflow-hidden rounded-full bg-stone-100"><div className="h-full bg-brand-500 transition-all" style={{ width: `${(progress.done / progress.total) * 100}%` }} /></div>}
          {errors.length > 0 && <Alert tone="error" className="mt-3"><ul className="list-disc pl-4">{errors.map((e) => <li key={e}>{e}</li>)}</ul></Alert>}
        </Card>

        {photos.length ? (
          <ol className="mt-6 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            {photos.map((p, i) => (
              <li key={p.id} draggable onDragStart={() => { dragged.current = i }} onDragOver={(e) => { if (dragged.current !== null) e.preventDefault() }}
                onDrop={(e) => { if (dragged.current !== null) { e.preventDefault(); move(dragged.current, i); dragged.current = null } }}
                className={cx('overflow-hidden rounded-2xl bg-white ring-1 ring-line', doomed.has(p.id) && 'opacity-50 ring-red-300', cover === p.id && 'ring-2 ring-brand-500')}>
                <div className="relative aspect-[4/3] bg-stone-100">
                  <img src={p.thumb} alt={p.alt} loading="lazy" className="size-full object-cover" />
                  <span className="absolute top-2 left-2 flex items-center gap-1 rounded-full bg-black/60 px-2 py-0.5 text-xs font-semibold text-white"><GripVertical className="size-3" aria-hidden />{i + 1}</span>
                  {cover === p.id && <span className="absolute top-2 right-2 flex items-center gap-1 rounded-full bg-brand-500 px-2 py-0.5 text-xs font-semibold text-white"><Star className="size-3" aria-hidden />Cover</span>}
                </div>
                <div className="space-y-2 p-3">
                  <label htmlFor={`caption-${p.id}`} className="sr-only">Caption for photo {i + 1}</label>
                  <input id={`caption-${p.id}`} value={p.caption || ''} maxLength={300} placeholder="Caption" onChange={(e) => caption(p.id, e.target.value)}
                    className="block w-full rounded-lg border-0 px-2.5 py-1.5 text-sm ring-1 ring-stone-200 focus:ring-2 focus:ring-brand-500 focus:outline-none" />
                  <div className="flex items-center justify-between gap-1 text-xs">
                    <button type="button" onClick={() => change(() => setCover(p.id))} aria-pressed={cover === p.id} className={cx('inline-flex items-center gap-1 rounded-full px-2 py-1 font-semibold', cover === p.id ? 'bg-brand-50 text-brand-700' : 'text-stone-600 hover:bg-stone-100')}><Star className="size-3.5" aria-hidden />Cover</button>
                    <span className="flex">
                      <button type="button" onClick={() => move(i, i - 1)} disabled={i === 0} className="grid size-7 place-items-center rounded-full text-stone-600 hover:bg-stone-100 disabled:opacity-30" aria-label={`Move photo ${i + 1} earlier`}><ArrowUp className="size-4" aria-hidden /></button>
                      <button type="button" onClick={() => move(i, i + 1)} disabled={i === photos.length - 1} className="grid size-7 place-items-center rounded-full text-stone-600 hover:bg-stone-100 disabled:opacity-30" aria-label={`Move photo ${i + 1} later`}><ArrowDown className="size-4" aria-hidden /></button>
                    </span>
                    <button type="button" onClick={() => toggleDelete(p.id)} aria-pressed={doomed.has(p.id)} className={cx('inline-flex items-center gap-1 rounded-full px-2 py-1 font-semibold', doomed.has(p.id) ? 'bg-red-600 text-white' : 'text-red-700 hover:bg-red-50')}><Trash2 className="size-3.5" aria-hidden />{doomed.has(p.id) ? 'Undo' : 'Delete'}</button>
                  </div>
                </div>
              </li>
            ))}
          </ol>
        ) : <p className="mt-6 text-center text-stone-500">No photos yet. Add some above.</p>}

        {photos.length > 0 && (
          <div className="sticky bottom-4 z-10 mt-8 flex flex-wrap items-center gap-2 rounded-2xl bg-white/95 p-3 shadow-[var(--shadow-lift)] backdrop-blur">
            <Button onClick={() => save()} disabled={busy}><Save className="size-4" aria-hidden />{busy ? 'Saving…' : 'Save changes'}</Button>
            {album.published
              ? <Button variant="secondary" onClick={() => save('0')} disabled={busy}>Save and unpublish</Button>
              : <Button variant="secondary" onClick={() => save('1')} disabled={busy}><Globe className="size-4" aria-hidden />Save and publish</Button>}
            {dirty && <span className="text-sm text-amber-700">Unsaved changes{doomed.size ? ` · ${doomed.size} to delete` : ''}</span>}
          </div>
        )}
      </Container>
    </>
  )
}
