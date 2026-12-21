// Renders the small markdown subset the backend sends: **bold** and *italic*.
// Backend text is escaped first so the result is safe to pass to v-html.
const escapeHtml = (text) =>
  text.replace(/[&<>"']/g, (char) =>
    ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[char]
  )

export function renderRichText(text) {
  if (typeof text !== 'string' || !text) return ''
  return escapeHtml(text)
    .replace(/\*\*([^*]+)\*\*/g, '<strong>$1</strong>')
    .replace(/\*([^*]+)\*/g, '<em>$1</em>')
}
