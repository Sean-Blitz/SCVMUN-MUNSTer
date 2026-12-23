/**
 * Report SPA page views to the backend traffic counter.
 *
 * The id is a random browser value kept in localStorage, not an account: the admin
 * dashboard counts page views, not people, and the server stores only a salted daily hash.
 * Admin pages are skipped in both the browser and the API so viewing the dashboard cannot
 * inflate the numbers.
 */
const VISITOR_KEY = 'scvmun.visitorId'

function getVisitorId() {
  try {
    let id = window.localStorage.getItem(VISITOR_KEY)
    if (!id) {
      id = window.crypto?.randomUUID?.() || `${Date.now()}-${Math.random().toString(36).slice(2)}`
      window.localStorage.setItem(VISITOR_KEY, id)
    }
    return id
  } catch {
    // Private mode or blocked storage: counting is optional, so skip it.
    return null
  }
}

export function trackVisit(route) {
  const path = route?.path
  if (typeof path !== 'string' || /^\/admin(\/|$)/.test(path) || path.startsWith('/api')) return

  const visitorId = getVisitorId()
  if (!visitorId) return

  const base = (import.meta.env.VITE_API_BASE_URL || '/api').replace(/\/$/, '')
  const body = JSON.stringify({ visitorId, path })
  try {
    const blob = new Blob([body], { type: 'application/json' })
    if (navigator.sendBeacon?.(`${base}/telemetry/visit`, blob)) return
    return fetch(`${base}/telemetry/visit`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body,
      keepalive: true
    })
  } catch {
    // Navigation must never be blocked or interrupted by analytics.
  }
}
