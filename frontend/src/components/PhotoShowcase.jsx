import { useState } from 'react'
import { formatDate } from '../lib/format'
import { AppLink } from '../lib/links'
import Lightbox from './Lightbox'
import { cx } from './ui'

/*
 * A few photos from an album, the first one large, opening in the full-screen
 * viewer. When the album holds more, the last tile leads to the rest.
 */
export function PhotoShowcase({ photos, count, url }) {
  const [open, setOpen] = useState(-1)
  const big = photos.length >= 5
  // Tiles that fill whole rows: the large one takes four places, in rows of four (two on phones).
  const shown = big ? photos.slice(0, photos.length - ((photos.length + 3) % 4)) : photos
  const hidden = count - shown.length
  return (
    <>
      <div className="grid grid-cols-2 gap-2 sm:gap-3 lg:grid-cols-4">
        {shown.map((p, i) => {
          const more = hidden > 0 && i === shown.length - 1 && i > 0
          const lead = big && i === 0
          const className = cx('group relative block overflow-hidden rounded-2xl bg-stone-200 focus-visible:ring-2 focus-visible:ring-brand-500 focus-visible:outline-none',
            lead ? 'col-span-2 row-span-2 aspect-[4/3] lg:aspect-auto' : 'aspect-[4/3]')
          const picture = (
            <img src={lead ? p.full : p.thumb} alt={more ? '' : p.alt} loading="lazy" decoding="async"
              className={cx('size-full object-cover transition duration-500 group-hover:scale-[1.03]', lead && 'lg:absolute lg:inset-0')} />
          )
          return more ? (
            <AppLink key={p.id} href={url} className={className} aria-label={`See all ${count} photos`}>
              {picture}
              <span aria-hidden className="absolute inset-0 grid place-items-center bg-black/55 text-2xl font-extrabold text-white">+{hidden + 1}</span>
            </AppLink>
          ) : (
            <a key={p.id} href={p.full} onClick={(e) => { e.preventDefault(); setOpen(i) }} className={className}
              aria-label={`Open photo: ${p.alt}`}>{picture}</a>
          )
        })}
      </div>
      {open >= 0 && <Lightbox photos={photos} index={open} onChange={setOpen} onClose={() => setOpen(-1)} />}
    </>
  )
}

/* Other albums, for a dark background. */
export function AlbumCovers({ albums }) {
  if (!albums.length) return null
  return (
    <ul className="mt-8 grid gap-4 sm:grid-cols-3">
      {albums.map((a) => (
        <li key={a.url}>
          <AppLink href={a.url} className="group flex items-center gap-4 rounded-2xl bg-white/[0.06] p-3 ring-1 ring-white/10 hover:bg-white/10">
            {a.cover && <img src={a.cover} alt="" loading="lazy" className="size-20 shrink-0 rounded-xl object-cover" />}
            <span className="min-w-0">
              <span className="line-clamp-2 font-bold">{a.title}</span>
              <span className="mt-1 block text-sm text-stone-300">{formatDate(a.date, { month: 'long', year: 'numeric' })} · {a.count} photo{a.count === 1 ? '' : 's'}</span>
            </span>
          </AppLink>
        </li>
      ))}
    </ul>
  )
}
