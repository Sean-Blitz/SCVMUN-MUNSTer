/**
 * Resolve a backend asset path (for example `/api/program/images/12`) against the API base.
 *
 * In production the SPA and the API share an origin, so the path is already correct. In
 * development VITE_API_BASE_URL points at a different port (http://localhost:8000/api);
 * leaving the path relative would send the image request to the Vite server instead.
 */
export function apiAssetUrl(value) {
  if (typeof value !== 'string' || !value.trim()) return null

  const url = value.trim()
  if (/^https?:\/\//i.test(url)) return url
  if (url.startsWith('//')) return null
  if (!url.startsWith('/')) return url

  const base = import.meta.env.VITE_API_BASE_URL || '/api'
  try {
    const origin = new URL(base, window.location.origin).origin
    return new URL(url, origin).href
  } catch {
    return url
  }
}
