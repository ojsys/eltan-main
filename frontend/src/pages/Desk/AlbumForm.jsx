import { useState } from 'react'
import { Head, router } from '@inertiajs/react'
import { ArrowLeft, ExternalLink, Globe, Trash2 } from 'lucide-react'
import { FormFields, appendField, useFormState } from '../../components/DjangoForm'
import PhotoManager, { usePhotos } from '../../components/PhotoManager'
import { Alert, Badge, Button, Card } from '../../components/ui'
import { DeskTitle, staffLayout } from '../../layouts/StaffLayout'
import { AppLink } from '../../lib/links'
import useUnsaved, { showFirstError } from '../../lib/useUnsaved'

const DISPLAY = ['layout', 'columns', 'show_captions']

function useDetails(form) {
  const [values, setValues, files, setFiles] = useFormState(form.fields)
  const [dirty, setDirty] = useState(false)
  return {
    dirty,
    state: [values, (change) => { setDirty(true); setValues(change) }, files, setFiles],
    appendTo: (data) => form.fields.forEach((f) => appendField(data, f.name, f, values[f.name])),
  }
}

function Shell({ title, intro, backUrl, actions, children }) {
  return (
    <div className="mx-auto max-w-5xl">
      <Head title={title} />
      <AppLink href={backUrl} className="mb-3 inline-flex items-center gap-1.5 text-sm font-semibold text-stone-600 hover:text-ink"><ArrowLeft className="size-4" aria-hidden />Photo albums</AppLink>
      <DeskTitle title={title} intro={intro}>{actions}</DeskTitle>
      {children}
    </div>
  )
}

const BAR = 'sticky bottom-0 z-20 -mx-4 flex flex-wrap items-center gap-2 border-t border-line bg-paper/95 px-4 py-4 backdrop-blur sm:mx-0 sm:px-0'

function NewAlbum({ form, action, backUrl }) {
  const details = useDetails(form)
  const [busy, setBusy] = useState(false)
  useUnsaved(details.dirty && !busy)
  const save = (e) => {
    e.preventDefault()
    const data = new FormData()
    details.appendTo(data)
    router.post(action, data, { forceFormData: true, onStart: () => setBusy(true), onFinish: () => { setBusy(false); showFirstError() } })
  }
  return (
    <Shell title="Create an album" intro="Name it first. You add the photos on the next page." backUrl={backUrl}>
      <form onSubmit={save} noValidate className="space-y-6">
        <Card className="p-5 sm:p-7">
          {form.error && <Alert tone="error" className="mb-5">{form.error}</Alert>}
          <FormFields schema={form} state={details.state} />
        </Card>
        <div className={BAR}>
          <Button type="submit" disabled={busy}>{busy ? 'Creating…' : 'Create and add photos'}</Button>
          <AppLink href={backUrl} className="rounded-full px-4 py-2 text-sm font-semibold text-stone-600 hover:bg-stone-100">Cancel</AppLink>
        </div>
      </form>
    </Shell>
  )
}

function EditAlbum({ form, action, backUrl, album, photos: initial, limits }) {
  const details = useDetails(form)
  const pictures = usePhotos({ photos: initial, coverId: album.coverId, uploadUrl: album.uploadUrl, limits })
  const { photos, doomed, progress } = pictures
  const [busy, setBusy] = useState(false)
  const dirty = details.dirty || pictures.dirty
  useUnsaved((dirty || !!progress) && !busy)
  const off = busy || !!progress

  const save = (e) => {
    e.preventDefault()
    if (off || !pictures.confirmed()) return
    const data = new FormData()
    details.appendTo(data)
    pictures.appendTo(data)
    const pressed = e.nativeEvent.submitter
    if (pressed?.name) data.append(pressed.name, pressed.value)
    router.post(action, data, { forceFormData: true, preserveScroll: true, onStart: () => setBusy(true), onFinish: () => { setBusy(false); showFirstError() } })
  }
  const remove = () => {
    if (window.confirm(`Delete this album and its ${photos.length} photo${photos.length === 1 ? '' : 's'}? This cannot be undone.`)) router.post(album.deleteUrl, {}, { forceFormData: true })
  }
  const pick = (wanted) => ({ ...form, fields: form.fields.filter((f) => DISPLAY.includes(f.name) === wanted) })

  return (
    <Shell title={album.title} intro={`${photos.length} photo${photos.length === 1 ? '' : 's'}`} backUrl={backUrl} actions={(
      <>
        <Badge tone={album.published ? 'live' : 'neutral'}>{album.published ? 'On the site' : 'Hidden'}</Badge>
        <a href={album.url} target="_blank" rel="noopener noreferrer" className="inline-flex items-center gap-1.5 rounded-full px-3 py-2 text-sm font-semibold text-stone-600 hover:bg-stone-100">{album.published ? 'See the album' : 'Preview'}<ExternalLink className="size-4" aria-hidden /></a>
      </>
    )}>
      <form onSubmit={save} noValidate className="space-y-6">
        {form.error && <Alert tone="error">{form.error}</Alert>}
        <section aria-label="Photos"><PhotoManager state={pictures} /></section>
        <Card as="section" className="p-5 sm:p-7">
          <h2 className="mb-5 text-lg font-bold">Details</h2>
          <FormFields schema={pick(false)} state={details.state} />
        </Card>
        <Card as="section" className="p-5 sm:p-7">
          <h2 className="mb-5 text-lg font-bold">How the album looks</h2>
          <FormFields schema={pick(true)} state={details.state} />
        </Card>
        <div className={BAR}>
          <Button type="submit" disabled={off}>{busy ? 'Saving…' : 'Save'}</Button>
          {album.published
            ? <Button type="submit" name="publish" value="0" variant="secondary" disabled={off}>Save and hide</Button>
            : <Button type="submit" name="publish" value="1" variant="secondary" disabled={off}><Globe className="size-4" aria-hidden />Save and put on the site</Button>}
          {dirty && <span className="text-sm text-amber-700">Unsaved changes{doomed.size ? `, ${doomed.size} to delete` : ''}</span>}
          {album.deleteUrl && <button type="button" onClick={remove} disabled={off} className="ml-auto inline-flex items-center gap-1.5 rounded-full px-3 py-2 text-sm font-semibold text-red-700 hover:bg-red-50"><Trash2 className="size-4" aria-hidden />Delete album</button>}
        </div>
      </form>
    </Shell>
  )
}

export default function AlbumForm(props) {
  return props.album ? <EditAlbum key={`${props.action}-${props.album.saved}`} {...props} /> : <NewAlbum {...props} />
}
AlbumForm.layout = staffLayout
