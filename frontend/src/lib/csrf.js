/* The current CSRF token. main.jsx refreshes it from every page Django sends. */
let token = ''
export const setCsrfToken = (value) => { token = value || token }
export const csrfToken = () => token
