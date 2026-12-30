import { useEffect } from 'react'
import { router } from '@inertiajs/react'

/* Ask before leaving a form with changes that have not been saved. */
export default function useUnsaved(dirty) {
  useEffect(() => {
    if (!dirty) return undefined
    const unload = (event) => event.preventDefault()
    window.addEventListener('beforeunload', unload)
    const stop = router.on('before', (event) => {
      if (event.detail.visit.method !== 'get') return undefined
      return window.confirm('Leave without saving your changes?')
    })
    return () => { window.removeEventListener('beforeunload', unload); stop() }
  }, [dirty])
}

/* After a failed save, bring the first problem into view. */
export function showFirstError() {
  setTimeout(() => {
    const found = document.querySelector('main [id$="-error"]') || document.querySelector('main [role="alert"]')
    found?.scrollIntoView({ block: 'center', behavior: 'smooth' })
  }, 60)
}
