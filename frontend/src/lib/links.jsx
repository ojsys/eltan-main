import { Link } from '@inertiajs/react'

/*
 * Pages already rebuilt in React. Links to these move inside the app without
 * reloading; anything else is still a Django template and gets a normal link.
 * Add a pattern here when a page is converted.
 */
const REACT_PAGES = [
  /^\/$/,
  /^\/about\/$/,
  /^\/events\/$/,
  /^\/news\/(\d+\/)?$/,
  /^\/accounts\/(login|register)\/$/,
  /^\/accounts\/password_reset(\/|_done\/|_complete)$/,
  /^\/dash\/$/,
  /^\/certificates\/$/,
  /^\/my-conferences\/$/,
  /^\/(conferences|conference-certificate)\/$/,
  /^\/conference\/(\d+\/(register\/|sponsor\/)?|registration\/\d+\/)$/,
  /^\/verify-conference-certificate\/[^/]+\/$/,
  /^\/staff\/conference-verification\/$/,
  /^\/staff\/((events|gallery)\/(new\/|\d+\/)?|content\/[\w-]+\/(new\/|\d+\/)?|settings\/[\w-]+\/)?$/,
  /^\/(sigs\/(\d+\/)?|add_sigs\/)$/,
  /^\/gallery\/([^/]+\/(manage\/)?)?$/,
  /^\/(resources|newsletters)\/$/,
  /^\/(accounts\/member_search\/|verify-certificate\/\d+\/|download_certificate\/download_certificate\/certificate\/)$/,
  /^\/profile\/update\/$/,
  /^\/subscribe\/$/,
  /^\/(subscribe_success|subscription_pending)\/$/,
  /^\/complete-subscription-payment\/\d+\/$/,
  /^\/portfolio\/(add\/|settings\/|\d+\/edit\/)?$/,
  /^\/members\/(directory\/|connections\/|notifications\/|posts\/\d+\/)?$/,
  /^\/members\/[\w-]+\/$/,
  /^\/members\/(me\/privacy\/|me\/edit\/|report\/\w+\/\d+\/)$/,
  /^\/members\/messages\/(\d+\/|to\/[\w-]+\/)?$/,
  /^\/jeltan\/(about\/|editorial-board\/|author-guidelines\/|policies\/|issues\/([\w-]+\/)?|articles\/[\w-]+\/|search\/|submit\/|my-submissions\/|submissions\/\d+\/(revise\/|resubmit\/|proof\/)?|review\/[^/]+\/)?$/,
  /^\/jeltan\/editor\/(submissions\/\d+\/(screen\/|copyedit\/|proof\/|invite\/|publish\/)?|portal\/|issues\/(new\/|\d+\/)?|articles\/(new\/|from-document\/|import\/([0-9a-f-]+\/)?|\d+\/(edit\/|generated\/))?)?$/,
  /^\/events\/(\d+\/(check-in\/)?|r\/[^/]+\/|certificates\/verify\/([^/]+\/)?|badges\/[^/]+\/)$/,
]

export function isReactPage(href) {
  if (!href || typeof href !== 'string') return false
  let url
  try {
    url = new URL(href, window.location.origin)
  } catch {
    return false
  }
  if (url.origin !== window.location.origin) return false
  return REACT_PAGES.some((pattern) => pattern.test(url.pathname))
}

export function isExternal(href) {
  return /^https?:\/\//.test(href || '') && !href.startsWith(window.location.origin)
}

/** A link that stays inside the React app when it can. */
export function AppLink({ href, children, external, ...rest }) {
  if (external || isExternal(href)) {
    return <a href={href} target="_blank" rel="noopener noreferrer" {...rest}>{children}</a>
  }
  if (isReactPage(href)) {
    return <Link href={href} {...rest}>{children}</Link>
  }
  return <a href={href} {...rest}>{children}</a>
}

export function isActive(currentUrl, href, { exact = false } = {}) {
  const path = (currentUrl || '').split(/[?#]/)[0]
  if (exact || href === '/') return path === href
  return path.startsWith(href)
}
