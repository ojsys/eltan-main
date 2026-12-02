import './app.css'
import { createElement } from 'react'
import { createRoot } from 'react-dom/client'
import { createInertiaApp, router } from '@inertiajs/react'
import SiteLayout from './layouts/SiteLayout'
import { csrfToken, setCsrfToken } from './lib/csrf'

const pages = import.meta.glob('./pages/**/*.jsx')

// Django checks the CSRF token on every POST. The token comes with each page.
router.on('navigate', (event) => setCsrfToken(event.detail.page.props.csrfToken))
router.on('before', (event) => {
  if (csrfToken()) event.detail.visit.headers['X-CSRFToken'] = csrfToken()
})

// A link to a page that is still a Django template comes back as HTML, not as
// a React page. Load it the ordinary way instead of showing an error.
router.on('invalid', (event) => {
  const response = event.detail.response
  const url = response?.request?.responseURL
  if (url && (response.headers?.['content-type'] || '').includes('text/html')) {
    event.preventDefault()
    window.location.href = url
  }
})

createInertiaApp({
  title: (title) => (title ? `${title} | ELTAN` : 'ELTAN | English Language Teachers Association of Nigeria'),
  resolve: async (name) => {
    const importPage = pages[`./pages/${name}.jsx`]
    if (!importPage) throw new Error(`No React page named ${name}`)
    const page = (await importPage()).default
    page.layout ??= (child) => createElement(SiteLayout, null, child)
    return page
  },
  setup({ el, App, props }) {
    setCsrfToken(props.initialPage.props.csrfToken)
    createRoot(el).render(createElement(App, props))
  },
  progress: { color: '#E67918', delay: 120 },
})
