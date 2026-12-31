import { useCallback, useEffect, useRef, useState } from 'react'
import { createPortal } from 'react-dom'
import useDialog from '../lib/useDialog'
import { Camera, ChevronLeft, ChevronRight, Download, Share2, X } from 'lucide-react'
import { AppLink } from '../lib/links'

/*
 * Full-screen viewer: swipe on touch screens, arrow keys and buttons on desktop,
 * Esc / backdrop / swipe down to close, and a #photo-<id> address so a single
 * photo can be linked to. Thumbnails stay plain links to the full image.
 * With `personal`, for a member's own pictures, there is no download or link.
 */
export default function Lightbox({ photos, index, onChange, onClose, personal = false }) {
  const photo = photos[index]
  const [status, setStatus] = useState('')
  const touch = useRef(null)
  const closeRef = useRef(null)
  const box = useDialog(onClose, { focus: closeRef, back: personal })
  const step = useCallback((d) => onChange((index + d + photos.length) % photos.length), [index, photos.length, onChange])

  useEffect(() => {
    const key = (e) => {
      if (photos.length < 2) return
      if (e.key === 'ArrowRight') step(1)
      else if (e.key === 'ArrowLeft') step(-1)
    }
    document.addEventListener('keydown', key)
    return () => document.removeEventListener('keydown', key)
  }, [step, photos.length])

  useEffect(() => {
    setStatus('')
    // Warm the neighbours so swiping does not wait on the network.
    ;[1, -1].forEach((d) => { const n = photos[(index + d + photos.length) % photos.length]; if (n) new Image().src = n.full })
  }, [index, photos])

  const share = async () => {
    const url = `${window.location.origin}${photo.url || `${window.location.pathname}#photo-${photo.id}`}`
    try {
      if (navigator.share) await navigator.share({ url, title: photo.caption || document.title })
      else { await navigator.clipboard.writeText(url); setStatus('Link copied') }
    } catch { /* the share sheet was dismissed */ }
  }

  return createPortal(
    <div ref={box} role="dialog" aria-modal="true" aria-label="Photo viewer" className="fixed inset-0 z-[60] flex flex-col bg-black/95 text-white"
      onClick={(e) => { if (e.target === e.currentTarget) onClose() }}
      onTouchStart={(e) => { touch.current = { x: e.touches[0].clientX, y: e.touches[0].clientY } }}
      onTouchEnd={(e) => {
        if (!touch.current) return
        const dx = e.changedTouches[0].clientX - touch.current.x
        const dy = e.changedTouches[0].clientY - touch.current.y
        touch.current = null
        if (Math.abs(dx) > 50 && Math.abs(dx) > Math.abs(dy)) { if (photos.length > 1) step(dx < 0 ? 1 : -1) }
        else if (dy > 90) onClose()
      }}>
      <div className="flex items-center justify-between gap-3 px-4 py-3 text-sm">
        <span aria-live="polite" className="text-white/70">{personal ? photo.title : `${index + 1} / ${photos.length}`}</span>
        <div className="flex items-center gap-1">
          {status && <span className="mr-2 text-white/70" role="status">{status}</span>}
          {photo.editUrl && <AppLink href={photo.editUrl} className="mr-2 inline-flex h-9 items-center gap-2 rounded-full bg-white/15 px-4 font-semibold hover:bg-white/25"><Camera className="size-4" aria-hidden />Change photo</AppLink>}
          {!personal && <a href={photo.full} download className="grid size-10 place-items-center rounded-full hover:bg-white/10" aria-label="Download this photo"><Download className="size-5" aria-hidden /></a>}
          {!personal && <button type="button" onClick={share} className="grid size-10 place-items-center rounded-full hover:bg-white/10" aria-label="Share a link to this photo"><Share2 className="size-5" aria-hidden /></button>}
          <button ref={closeRef} type="button" onClick={onClose} className="grid size-10 place-items-center rounded-full hover:bg-white/10" aria-label="Close"><X className="size-6" aria-hidden /></button>
        </div>
      </div>
      <div className="relative flex min-h-0 flex-1 items-center justify-center px-2 sm:px-16" onClick={(e) => { if (e.target === e.currentTarget) onClose() }}>
        <img key={photo.id} src={photo.full} alt={photo.alt} className="max-h-full max-w-full animate-fade-up object-contain select-none" draggable={false} />
        {photos.length > 1 && (
          <>
            <button type="button" onClick={() => step(-1)} className="absolute left-3 hidden size-12 place-items-center rounded-full bg-white/10 hover:bg-white/20 sm:grid" aria-label="Previous photo"><ChevronLeft className="size-6" aria-hidden /></button>
            <button type="button" onClick={() => step(1)} className="absolute right-3 hidden size-12 place-items-center rounded-full bg-white/10 hover:bg-white/20 sm:grid" aria-label="Next photo"><ChevronRight className="size-6" aria-hidden /></button>
          </>
        )}
      </div>
      <p className="min-h-12 px-6 py-3 text-center text-sm text-white/85">{photo.caption}</p>
    </div>,
    document.body,
  )
}
