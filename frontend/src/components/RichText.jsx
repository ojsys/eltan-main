import { useEffect, useRef, useState } from 'react'
import { cx } from './ui'

/*
 * Rich text with a short toolbar. It is the editor the admin already uses
 * (django-ckeditor), so text written in either place opens unchanged in the other.
 * Loaded only on pages that need it; if it cannot load, the plain box still works.
 */
const SCRIPT = '/static/ckeditor/ckeditor/ckeditor.js'
let loading

function loadEditor() {
  loading ??= new Promise((resolve, reject) => {
    if (window.CKEDITOR) { resolve(window.CKEDITOR); return }
    const script = document.createElement('script')
    script.src = SCRIPT
    script.onload = () => resolve(window.CKEDITOR)
    script.onerror = () => { loading = undefined; reject(new Error('The editor did not load')) }
    document.head.appendChild(script)
  })
  return loading
}

const CONFIG = {
  versionCheck: false,
  title: false,
  height: 220,
  removePlugins: 'elementspath',
  disableNativeSpellChecker: false,
  toolbar: [['Format', 'Bold', 'Italic'], ['BulletedList', 'NumberedList', 'Blockquote'], ['Link', 'Unlink', 'Table'], ['RemoveFormat', 'Undo', 'Redo']],
  format_tags: 'p;h2;h3',
  // Keep whatever is already in the text, but bring in only plain structure from a paste.
  allowedContent: true,
  pasteFilter: 'p h2 h3 ul ol li strong em blockquote table thead tbody tr th td; a[!href]',
}

export default function RichText({ id, value, onChange, invalid }) {
  const box = useRef(null)
  const editor = useRef(null)
  const latest = useRef({ value, onChange })
  latest.current = { value, onChange }
  const [ready, setReady] = useState(false)

  useEffect(() => {
    let gone = false
    loadEditor().then((CKEDITOR) => {
      if (gone || !box.current) return
      const instance = CKEDITOR.replace(box.current, CONFIG)
      editor.current = instance
      const label = document.querySelector(`label[for="${id}"]`)?.textContent
      const send = () => {
        const html = instance.getData()
        if (html !== latest.current.value) latest.current.onChange(html)
      }
      instance.on('instanceReady', () => {
        if (gone) return
        instance.editable()?.setAttribute('aria-label', label || 'Text')
        // Listen only from here: opening a text must not count as changing it.
        instance.on('change', send)
        instance.on('blur', send)
        setReady(true)
      })
    }).catch(() => {})
    return () => {
      gone = true
      const instance = editor.current
      editor.current = null
      if (!instance) return
      if (instance.status === 'ready') instance.destroy(true)
      else instance.on('instanceReady', () => instance.destroy(true))
    }
  }, [id])

  // The value was replaced from outside, for example by the server after a failed save.
  useEffect(() => {
    const instance = editor.current
    if (ready && instance && !instance.focusManager.hasFocus && instance.getData() !== value) instance.setData(value)
  }, [value, ready])

  return (
    <div className={cx('overflow-hidden rounded-xl bg-white ring-1 ring-inset', invalid ? 'ring-red-400' : 'ring-stone-300')}>
      <textarea id={id} ref={box} rows={9} defaultValue={value} onChange={(e) => onChange(e.target.value)} aria-invalid={invalid || undefined}
        className="block w-full border-0 bg-transparent px-3.5 py-2.5 text-[0.95rem] focus:outline-none" />
    </div>
  )
}
