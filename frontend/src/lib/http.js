import { router } from '@inertiajs/react'
import { csrfToken } from './csrf'

/*
 * For the few actions that update a part of the page in place (reacting,
 * commenting, loading more posts): a form post or GET that Django answers with
 * JSON because the request asks for it. Everything else goes through Inertia.
 */
export async function postJSON(url, data = {}) {
  const body = new FormData()
  Object.entries(data).forEach(([key, value]) => { if (value !== undefined && value !== null) body.append(key, value) })
  const response = await fetch(url, {
    method: 'POST',
    body,
    credentials: 'same-origin',
    headers: { Accept: 'application/json', 'X-CSRFToken': csrfToken(), 'X-Requested-With': 'XMLHttpRequest' },
  })
  const json = await response.json().catch(() => ({}))
  if (!response.ok) throw new Error(json.error || 'Something went wrong. Please try again.')
  return json
}

export async function getJSON(url) {
  const response = await fetch(url, { credentials: 'same-origin', headers: { Accept: 'application/json' } })
  if (!response.ok) throw new Error('Could not load more. Please try again.')
  return response.json()
}

/** Post a form through Inertia as form data (Django reads request.POST), staying on the page. */
export function postForm(url, data = {}, options = {}) {
  router.post(url, data, { preserveScroll: true, forceFormData: true, ...options })
}
