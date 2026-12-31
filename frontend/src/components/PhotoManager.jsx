import { useRef, useState } from 'react'
import { ArrowDown, ArrowUp, GripVertical, ImagePlus, Star, Trash2 } from 'lucide-react'
import { csrfToken } from '../lib/csrf'
import shrinkImage from '../lib/shrinkImage'
import { Alert, Card, cx } from './ui'

/* One request per file, so a big batch shows progress and one bad file does not sink the rest. */
async function uploadOne(url, file, limits) {
  if (file.size > limits.maxMb * 1024 * 1024) return { errors: [`${file.name} is larger than ${limits.maxMb} MB.`] }
  const body = new FormData()
  body.append('images', await shrinkImage(file, limits.side))
  try {
    const response = await fetch(url, { method: 'POST', body, credentials: 'same-origin', headers: { Accept: 'application/json', 'X-CSRFToken': csrfToken() } })
    return await response.json()
  } catch {
    return { errors: [`${file.name} could not be uploaded. Check your connection and try it again.`] }
  }
}

const size = (bytes) => (bytes < 1024 * 1024 ? `${Math.max(1, Math.round(bytes / 1024))} KB` : `${(bytes / 1024 / 1024).toFixed(1)} MB`)

/*
 * The working copy of an album's photos. Uploads are stored at once; order,
 * captions, cover and deletions wait for the page to be saved, when appendTo()
 * adds them to the form. Remount (a new key) after a save to start afresh.
 */
export function usePhotos({ photos: initial, coverId, uploadUrl, limits }) {
  const [photos, setPhotos] = useState(initial)
  const [cover, setCover] = useState(coverId)
  const [doomed, setDoomed] = useState(new Set())
  const [progress, setProgress] = useState(null)
  const [errors, setErrors] = useState([])
  const [added, setAdded] = useState(null)
  const [dirty, setDirty] = useState(false)

  const change = (fn) => { fn(); setDirty(true) }
  const move = (from, to) => change(() => setPhotos((list) => {
    if (to < 0 || to >= list.length) return list
    const next = [...list]; const [item] = next.splice(from, 1); next.splice(to, 0, item); return next
  }))
  const caption = (id, value) => change(() => setPhotos((list) => list.map((p) => (p.id === id ? { ...p, caption: value } : p))))
  const toggleDelete = (id) => change(() => setDoomed((set) => { const next = new Set(set); next.has(id) ? next.delete(id) : next.add(id); return next }))
  const chooseCover = (id) => change(() => setCover(id))

  const upload = async (list) => {
    if (!list.length) return
    setErrors([])
    setAdded(null)
    const total = { count: 0, before: 0, after: 0 }
    for (let i = 0; i < list.length; i += 1) {
      setProgress({ done: i, total: list.length })
      const result = await uploadOne(uploadUrl, list[i], limits)
      const stored = result.added || []
      if (result.errors?.length) setErrors((all) => [...all, ...result.errors])
      if (stored.length) {
        total.count += 1; total.before += list[i].size; total.after += stored[0].bytes
        setPhotos((all) => [...all, ...stored])
      }
    }
    setProgress(null)
    if (total.count) setAdded(total)
  }

  const appendTo = (data) => {
    photos.forEach((p) => { data.append('order', p.id); data.append(`caption-${p.id}`, p.caption || '') })
    if (cover) data.append('cover', cover)
    doomed.forEach((id) => data.append('delete', id))
  }
  const confirmed = () => !doomed.size || window.confirm(`Delete ${doomed.size} photo${doomed.size === 1 ? '' : 's'}? This cannot be undone.`)

  return { photos, cover, doomed, progress, errors, added, dirty, limits, move, caption, toggleDelete, chooseCover, upload, appendTo, confirmed }
}

export default function PhotoManager({ state }) {
  const { photos, cover, doomed, progress, errors, added, limits, move, caption, toggleDelete, chooseCover, upload } = state
  const dragged = useRef(null)
  return (
    <>
      <Card className="p-5"
        onDragOver={(e) => { if (e.dataTransfer.types.includes('Files')) e.preventDefault() }}
        onDrop={(e) => { if (e.dataTransfer.files.length && !progress) { e.preventDefault(); upload([...e.dataTransfer.files]) } }}>
        <label className="flex cursor-pointer flex-col items-center gap-2 rounded-2xl border-2 border-dashed border-stone-300 px-6 py-8 text-center hover:border-brand-400 hover:bg-brand-50/40">
          <ImagePlus className="size-8 text-brand-500" aria-hidden />
          <span className="font-semibold">{progress ? `Uploading ${progress.done + 1} of ${progress.total}…` : 'Add photos'}</span>
          <span className="text-sm text-stone-500">Drop them here or choose files. JPEG, PNG or WebP, up to {limits.maxMb} MB each. Every photo is made smaller for you, to {limits.keptKb} KB or less, and its location data removed.</span>
          <input type="file" accept="image/jpeg,image/png,image/webp" multiple className="sr-only" disabled={!!progress} onChange={(e) => { const chosen = [...e.target.files]; e.target.value = ''; upload(chosen) }} />
        </label>
        {progress && <div className="mt-3 h-2 overflow-hidden rounded-full bg-stone-100"><div className="h-full bg-brand-500 transition-all" style={{ width: `${(progress.done / progress.total) * 100}%` }} /></div>}
        {added && !progress && <p role="status" className="mt-3 text-sm font-medium text-emerald-800">{added.count} photo{added.count === 1 ? '' : 's'} added{added.after < added.before ? `. ${size(added.before)} became ${size(added.after)}` : ''}.</p>}
        {errors.length > 0 && <Alert tone="error" className="mt-3"><ul className="list-disc pl-4">{errors.map((e, i) => <li key={i}>{e}</li>)}</ul></Alert>}
      </Card>

      {photos.length ? (
        <ol className="mt-6 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {photos.map((p, i) => (
            <li key={p.id} draggable onDragStart={() => { dragged.current = i }} onDragEnd={() => { dragged.current = null }} onDragOver={(e) => { if (dragged.current !== null) e.preventDefault() }}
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
                  <button type="button" onClick={() => chooseCover(p.id)} aria-pressed={cover === p.id} className={cx('inline-flex items-center gap-1 rounded-full px-2 py-1 font-semibold', cover === p.id ? 'bg-brand-50 text-brand-700' : 'text-stone-600 hover:bg-stone-100')}><Star className="size-3.5" aria-hidden />Cover</button>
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
    </>
  )
}
