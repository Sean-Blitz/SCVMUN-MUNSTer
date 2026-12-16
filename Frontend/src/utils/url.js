/**
 * Only absolute http(s) URLs may be used as an href.
 *
 * The backend refuses any other scheme when a link is saved, but a value could already be in
 * the database from before that check (or arrive from a future caller). Keeping the rule at
 * the rendering boundary means an unsafe value becomes a non-link instead of executing.
 */
export function safeHref(value) {
  if (typeof value !== 'string' || !value.trim()) return null

  try {
    const url = new URL(value.trim())
    return url.protocol === 'http:' || url.protocol === 'https:' ? url.href : null
  } catch {
    return null
  }
}
