import { call as frappeCall } from 'frappe-ui'

/** Call a whitelisted method from either a Frappe Website or Desk page. */
export function call(method, args = {}) {
  // frappe-ui checks window.csrf_token, but Desk keeps it on frappe.csrf_token.
  const csrfToken = globalThis.frappe?.csrf_token || globalThis.csrf_token
  const options = csrfToken && csrfToken !== '{{ csrf_token }}'
    ? { headers: { 'X-Frappe-CSRF-Token': csrfToken } }
    : {}

  return frappeCall(method, args, options)
}
