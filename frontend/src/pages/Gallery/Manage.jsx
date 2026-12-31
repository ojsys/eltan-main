import { useState } from 'react'
import { Head, router } from '@inertiajs/react'
import { ExternalLink, Globe, Save } from 'lucide-react'
import PhotoManager, { usePhotos } from '../../components/PhotoManager'
import { Button, ButtonLink, Container, Eyebrow } from '../../components/ui'
import { AppLink } from '../../lib/links'
import useUnsaved from '../../lib/useUnsaved'

/* For gallery managers without a staff account. Staff use Desk/AlbumForm. */
function Album({ album, photos: initial, urls, limits }) {
  const state = usePhotos({ photos: initial, coverId: album.coverId, uploadUrl: urls.upload, limits })
  const { photos, dirty, doomed, progress } = state
  const [busy, setBusy] = useState(false)
  useUnsaved((dirty || !!progress) && !busy)

  const save = (publish) => {
    if (!state.confirmed()) return
    const data = new FormData()
    state.appendTo(data)
    if (publish !== undefined) data.append('publish', publish)
    router.post(urls.save, data, { preserveScroll: true, onStart: () => setBusy(true), onFinish: () => setBusy(false) })
  }
  const off = busy || !!progress

  return (
    <Container className="py-10">
      <Head title={`Manage ${album.title}`} />
      <Eyebrow className="mb-2"><AppLink href={urls.index} className="hover:underline">Gallery</AppLink> · Manage</Eyebrow>
      <div className="mb-6 flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-3xl font-extrabold tracking-tight">{album.title}</h1>
          <p className="mt-1 text-stone-600">{photos.length} photo{photos.length === 1 ? '' : 's'} · {album.published ? 'published' : 'not published'}</p>
        </div>
        <ButtonLink href={album.url} variant="secondary" size="sm"><ExternalLink className="size-4" aria-hidden />View album</ButtonLink>
      </div>
      <PhotoManager state={state} />
      {photos.length > 0 && (
        <div className="sticky bottom-4 z-10 mt-8 flex flex-wrap items-center gap-2 rounded-2xl bg-white/95 p-3 shadow-[var(--shadow-lift)] backdrop-blur">
          <Button onClick={() => save()} disabled={off}><Save className="size-4" aria-hidden />{busy ? 'Saving…' : 'Save changes'}</Button>
          {album.published
            ? <Button variant="secondary" onClick={() => save('0')} disabled={off}>Save and unpublish</Button>
            : <Button variant="secondary" onClick={() => save('1')} disabled={off}><Globe className="size-4" aria-hidden />Save and publish</Button>}
          {dirty && <span className="text-sm text-amber-700">Unsaved changes{doomed.size ? ` · ${doomed.size} to delete` : ''}</span>}
        </div>
      )}
    </Container>
  )
}

export default function Manage(props) {
  return <Album key={props.album.saved} {...props} />
}
