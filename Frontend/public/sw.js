/**
 * Offline support for the two public screens: the sign-in page and the Event Program.
 *
 * Every handled request is network-first. A successful response is written to the cache so
 * the next visit can use it, but the network always gets the first attempt; local data is
 * only used when the request fails, times out, or comes back as an HTTP error.
 *
 * The scope is deliberately narrow:
 *   - navigation to `/` and `/program` (both render from the same Vite index.html shell)
 *   - the hashed files Vite emits under /assets/
 *   - the public API routes those screens read
 *
 * `/api/auth`, `/api/admin`, all protected dashboard endpoints and every non-GET request
 * pass straight through untouched. Caching a session response would leave one account's
 * data on a shared device, and a cached login POST would replay an authentication request
 * that has to reach the server. The service worker has no access to the app's session.
 */

// Written into the worker by the build plugin in vite.config.js. The fallbacks keep the
// file valid when the Vite dev server serves it, where registration is turned off.
const BUILD_VERSION = '__SCVMUN_BUILD_VERSION__'
const PRECACHE_URLS = []

const CACHE_PREFIX = 'scvmun-public-'
const CACHE_NAME = `${CACHE_PREFIX}${BUILD_VERSION}`
const SHELL_URL = '/index.html'

// Long enough for a spotty connection to answer, short enough that a stalled request
// falls back instead of leaving the page waiting. Only the wait for headers counts: once
// the response has started, its body is streamed to the page normally.
const NETWORK_TIMEOUT_MS = 6000

// Both public routes render index.html; the Vue router chooses the view after boot.
const NAVIGATION_PATHS = new Set(['/', '/program'])

// The public data the login screen and Event Program read. `/api/program/images/...` and
// `/api/conference/links` are covered by these prefixes.
const PUBLIC_API_PREFIXES = ['/api/program', '/api/conference']

const isWithin = (pathname, prefix) =>
  pathname === prefix || pathname.startsWith(`${prefix}/`)

const isPublicApi = (pathname) =>
  PUBLIC_API_PREFIXES.some((prefix) => isWithin(pathname, prefix))

const normalizePath = (pathname) =>
  pathname.length > 1 ? pathname.replace(/\/+$/, '') || '/' : pathname

// ---------- install: fill the cache before the first offline visit ----------

self.addEventListener('install', (event) => {
  event.waitUntil(precache())
})

async function precache() {
  const cache = await caches.open(CACHE_NAME)

  // The shell is the one required file: without it there is no offline page to show. A
  // failed asset must not abort the install, because the runtime handler caches it the
  // next time the screen loads online and a partial precache still beats none.
  const shell = await fetch(SHELL_URL, { cache: 'no-store' })
  if (!shell.ok) {
    throw new Error(`Service worker could not cache ${SHELL_URL} (${shell.status})`)
  }
  await cache.put(SHELL_URL, shell)

  await Promise.all(
    PRECACHE_URLS.filter((url) => url !== SHELL_URL).map(async (url) => {
      try {
        const response = await fetch(url)
        if (response.ok) await cache.put(url, response)
      } catch {
        // Also tolerated offline: the runtime handler fills this gap on the next visit.
      }
    })
  )
}

// ---------- activate: remove caches from older builds ----------

self.addEventListener('activate', (event) => {
  event.waitUntil(
    (async () => {
      const keys = await caches.keys()
      await Promise.all(
        keys
          .filter((key) => key.startsWith(CACHE_PREFIX) && key !== CACHE_NAME)
          .map((key) => caches.delete(key))
      )
      await self.clients.claim()
    })()
  )
})

// ---------- fetch: network first, cache fallback ----------

self.addEventListener('fetch', (event) => {
  const { request } = event
  if (request.method !== 'GET') return

  const url = new URL(request.url)
  if (url.origin !== self.location.origin) return

  const navigation = request.mode === 'navigate'
  const pathname = normalizePath(url.pathname)

  if (navigation) {
    if (!NAVIGATION_PATHS.has(pathname)) return
  } else if (!pathname.startsWith('/assets/') && !isPublicApi(url.pathname)) {
    return
  }

  event.respondWith(networkFirst(request, navigation))
})

async function networkFirst(request, navigation) {
  const cache = await caches.open(CACHE_NAME)
  let response

  try {
    response = await fetchWithTimeout(request)
  } catch (error) {
    const fallback = await findFallback(cache, request, navigation)
    if (fallback) return fallback
    throw error
  }

  if (isCacheable(response)) {
    // A full or unavailable cache must not turn a successful network response into an
    // error, so the write is best-effort.
    await cache.put(request, response.clone()).catch(() => {})
    return response
  }

  // A server error is still a failed request. Prefer the last good copy; if there is
  // none, hand the error response back so the app can show its own retry state.
  const fallback = await findFallback(cache, request, navigation)
  return fallback || response
}

async function findFallback(cache, request, navigation) {
  const cached = await cache.match(request)
  if (cached) return cached

  // The two public routes share the same shell, so a navigation can use it even when
  // that exact path was never cached.
  if (navigation) return cache.match(SHELL_URL)
  return undefined
}

const isCacheable = (response) =>
  response.ok && response.type === 'basic' && response.status !== 206

function fetchWithTimeout(request) {
  const controller = new AbortController()
  const timer = setTimeout(() => controller.abort(), NETWORK_TIMEOUT_MS)
  return fetch(request, { signal: controller.signal }).finally(() => clearTimeout(timer))
}
