import { useCallback, useEffect, useRef, useState } from 'react'
import { ChevronLeft, ChevronRight, Download, Share2, X } from 'lucide-react'

/*
 * Full-screen viewer: swipe on touch screens, arrow keys and buttons on desktop,
 * Esc / backdrop / swipe down to close, and a #photo-<id> address so a single
 * photo can be linked to. Thumbnails stay plain links to the full image.
 */
export default function Lightbox({ photos, index, onChange, onClose }) {
  const photo = photos[index]
  const [status, setStatus] = useState('')
  const touch = useRef(null)
  const closeRef = useRef(null)
  const step = useCallback((d) => onChange((index + d + photos.length) % photos.length), [index, photos.length, onChange])

  useEffect(() => {
    const key = (e) => {
      if (e.key === 'Escape') onClose()
      else if (e.key === 'ArrowRight') step(1)
      else if (e.key === 'ArrowLeft') step(-1)
    }
    document.addEventListener('keydown', key)
    document.body.style.overflow = 'hidden'
    closeRef.current?.focus()
    return () => { document.removeEventListener('keydown', key); document.body.style.overflow = '' }
  }, [step, onClose])

  useEffect(() => {
    setStatus('')
    // Warm the neighbours so swiping does not wait on the network.
    ;[1, -1].forEach((d) => { const n = photos[(index + d + photos.length) % photos.length]; if (n) new Image().src = n.full })
  }, [index, photos])

  const share = async () => {
    const url = `${window.location.origin}${window.location.pathname}#photo-${photo.id}`
    try {
      if (navigator.share) await navigator.share({ url, title: photo.caption || document.title })
      else { await navigator.clipboard.writeText(url); setStatus('Link copied') }
    } catch { /* the share sheet was dismissed */ }
  }

  return (
    <div role="dialog" aria-modal="true" aria-label="Photo viewer" className="fixed inset-0 z-[60] flex flex-col bg-black/95 text-white"
      onClick={(e) => { if (e.target === e.currentTarget) onClose() }}
      onTouchStart={(e) => { touch.current = { x: e.touches[0].clientX, y: e.touches[0].clientY } }}
      onTouchEnd={(e) => {
        if (!touch.current) return
        const dx = e.changedTouches[0].clientX - touch.current.x
        const dy = e.changedTouches[0].clientY - touch.current.y
        touch.current = null
        if (Math.abs(dx) > 50 && Math.abs(dx) > Math.abs(dy)) step(dx < 0 ? 1 : -1)
        else if (dy > 90) onClose()
      }}>
      <div className="flex items-center justify-between gap-3 px-4 py-3 text-sm">
        <span aria-live="polite" className="text-white/70">{index + 1} / {photos.length}</span>
        <div className="flex items-center gap-1">
          {status && <span className="mr-2 text-white/70" role="status">{status}</span>}
          <a href={photo.full} download className="grid size-10 place-items-center rounded-full hover:bg-white/10" aria-label="Download this photo"><Download className="size-5" aria-hidden /></a>
          <button type="button" onClick={share} className="grid size-10 place-items-center rounded-full hover:bg-white/10" aria-label="Share a link to this photo"><Share2 className="size-5" aria-hidden /></button>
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
    </div>
  )
}
