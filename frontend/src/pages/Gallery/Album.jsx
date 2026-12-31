import { useCallback, useEffect, useState } from 'react'
import { Head } from '@inertiajs/react'
import { CalendarDays, Images, Pencil } from 'lucide-react'
import { formatDate } from '../../lib/format'
import { AppLink } from '../../lib/links'
import { Alert, ButtonLink, Container, EmptyState, Eyebrow, cx } from '../../components/ui'
import Lightbox from '../../components/Lightbox'

const COLS = { 2: 'sm:columns-2', 3: 'sm:columns-2 lg:columns-3', 4: 'sm:columns-3 lg:columns-4', 5: 'sm:columns-3 lg:columns-5', 6: 'sm:columns-3 lg:columns-6' }
const GRID = { 2: 'sm:grid-cols-2', 3: 'sm:grid-cols-3', 4: 'sm:grid-cols-3 lg:grid-cols-4', 5: 'sm:grid-cols-4 lg:grid-cols-5', 6: 'sm:grid-cols-4 lg:grid-cols-6' }

export default function Album({ album, photos, manageUrl, indexUrl }) {
  const [open, setOpen] = useState(-1)
  const show = useCallback((i) => {
    setOpen(i)
    history.replaceState(history.state, '', i < 0 ? window.location.pathname + window.location.search : `#photo-${photos[i].id}`)
  }, [photos])
  // A shared #photo-<id> link opens straight onto that photo.
  useEffect(() => {
    const match = window.location.hash.match(/^#photo-(\d+)$/)
    if (match) { const i = photos.findIndex((p) => String(p.id) === match[1]); if (i >= 0) setOpen(i) }
  }, [photos])
  const masonry = album.layout !== 'grid'
  return (
    <>
      <Head title={`${album.title} — Gallery`} />
      <section className="border-b border-line bg-white">
        <Container className="py-10 sm:py-12">
          <Eyebrow className="mb-2"><AppLink href={indexUrl} className="hover:underline">Gallery</AppLink>{album.category && ` · ${album.category}`}</Eyebrow>
          <div className="flex flex-wrap items-end justify-between gap-4">
            <div>
              <h1 className="text-3xl font-extrabold tracking-tight text-balance sm:text-4xl">{album.title}</h1>
              <p className="mt-2 flex flex-wrap items-center gap-x-4 gap-y-1 text-stone-600">
                <span className="inline-flex items-center gap-1.5"><CalendarDays className="size-4 text-brand-500" aria-hidden />{formatDate(album.date, { day: 'numeric', month: 'long', year: 'numeric' })}</span>
                <span className="inline-flex items-center gap-1.5"><Images className="size-4 text-brand-500" aria-hidden />{photos.length} photo{photos.length === 1 ? '' : 's'}</span>
                {album.event && <AppLink href={album.event.url} className="font-semibold text-brand-700 hover:underline">{album.event.title}</AppLink>}
              </p>
            </div>
            {manageUrl && <ButtonLink href={manageUrl} variant="secondary" size="sm"><Pencil className="size-4" aria-hidden />Manage photos</ButtonLink>}
          </div>
          {album.description && <p className="mt-4 max-w-3xl whitespace-pre-line text-stone-700">{album.description}</p>}
        </Container>
      </section>
      <Container className="py-8">
        {!album.published && <Alert tone="warning" className="mb-6">This album is not published: only staff can see it.</Alert>}
        {photos.length ? (
          <div className={masonry ? cx('columns-2 gap-3 [&>*]:mb-3', COLS[album.columns]) : cx('grid grid-cols-2 gap-3', GRID[album.columns])}>
            {photos.map((p, i) => (
              <a key={p.id} id={`photo-${p.id}`} href={p.full} onClick={(e) => { e.preventDefault(); show(i) }}
                aria-label={`Open photo ${i + 1} of ${photos.length}${p.caption ? `: ${p.caption}` : ''}`}
                className="group block break-inside-avoid overflow-hidden rounded-xl bg-stone-200 focus-visible:ring-2 focus-visible:ring-brand-500 focus-visible:outline-none">
                <img src={p.thumb} alt={p.alt} width={p.width || undefined} height={p.height || undefined}
                  loading={i > 11 ? 'lazy' : undefined} fetchPriority={i === 0 ? 'high' : undefined} decoding="async"
                  className={cx('w-full transition duration-500 group-hover:scale-[1.03]', masonry ? 'h-auto' : 'aspect-square object-cover')} />
                {album.showCaptions && p.caption && <span aria-hidden className="block bg-white px-3 py-2 text-xs text-stone-600">{p.caption}</span>}
              </a>
            ))}
          </div>
        ) : <EmptyState icon={Images} title="No photos yet">Photos for this album are on their way.</EmptyState>}
      </Container>
      {open >= 0 && <Lightbox photos={photos} index={open} onChange={show} onClose={() => show(-1)} />}
    </>
  )
}
