// A deliberately small, HTML-free Markdown parser for full-screen announcements.
// It produces a Vue-rendered node tree instead of an HTML string; raw HTML is never parsed.

const listPattern = /^\s{0,3}([-*+]|\d+[.)])\s+(.*)$/

export function isSafeAnnouncementUrl(raw) {
  const url = String(raw || '').trim()
  if (!url) return false
  if (/^(https?:\/\/|mailto:)\S+$/i.test(url)) return true
  return /^\/(?!\/)\S*$/.test(url)
}

function addText(nodes, text) {
  if (!text) return
  const last = nodes[nodes.length - 1]
  if (last && last.type === 'text') last.text += text
  else nodes.push({ type: 'text', text })
}

function parseInline(text) {
  const nodes = []
  let buffer = ''
  let index = 0

  const flush = () => {
    addText(nodes, buffer)
    buffer = ''
  }

  while (index < text.length) {
    if (text[index] === '\n') {
      flush()
      nodes.push({ type: 'br' })
      index += 1
      continue
    }

    if (text.startsWith('**', index)) {
      const close = text.indexOf('**', index + 2)
      if (close > index + 2) {
        flush()
        nodes.push({ type: 'strong', children: parseInline(text.slice(index + 2, close)) })
        index = close + 2
        continue
      }
    }

    if (text[index] === '*' && text[index + 1] !== '*') {
      const close = text.indexOf('*', index + 1)
      if (close > index + 1) {
        flush()
        nodes.push({ type: 'em', children: parseInline(text.slice(index + 1, close)) })
        index = close + 1
        continue
      }
    }

    if (text[index] === '[') {
      const labelEnd = text.indexOf('](', index + 1)
      const urlEnd = labelEnd === -1 ? -1 : text.indexOf(')', labelEnd + 2)
      if (labelEnd > index + 1 && urlEnd > labelEnd + 2) {
        const url = text.slice(labelEnd + 2, urlEnd)
        if (isSafeAnnouncementUrl(url)) {
          flush()
          nodes.push({
            type: 'link',
            href: url.trim(),
            children: parseInline(text.slice(index + 1, labelEnd))
          })
          index = urlEnd + 1
          continue
        }
      }
    }

    buffer += text[index]
    index += 1
  }

  flush()
  return nodes
}

function isBlockBoundary(line) {
  return (
    /^\s{0,3}#{1,6}\s+/.test(line) ||
    /^\s{0,3}>\s?/.test(line) ||
    listPattern.test(line)
  )
}

export function parseAnnouncementMarkdown(source) {
  if (typeof source !== 'string' || !source.trim()) return []
  const lines = source.replace(/\r\n?/g, '\n').split('\n')
  const blocks = []
  let index = 0

  while (index < lines.length) {
    const line = lines[index].trimEnd()
    if (!line.trim()) {
      index += 1
      continue
    }

    const heading = /^\s{0,3}(#{1,6})\s+(.+)$/.exec(line)
    if (heading) {
      blocks.push({
        type: 'heading',
        level: heading[1].length <= 3 ? 3 : 4,
        inline: parseInline(heading[2].trim())
      })
      index += 1
      continue
    }

    const quote = /^\s{0,3}>\s?(.*)$/.exec(line)
    if (quote) {
      const linesOut = []
      while (index < lines.length) {
        const match = /^\s{0,3}>\s?(.*)$/.exec(lines[index].trimEnd())
        if (!match) break
        linesOut.push(match[1])
        index += 1
      }
      blocks.push({ type: 'quote', inline: parseInline(linesOut.join('\n')) })
      continue
    }

    const listMatch = listPattern.exec(line)
    if (listMatch) {
      const ordered = /\d/.test(listMatch[1])
      const items = []
      while (index < lines.length) {
        const match = listPattern.exec(lines[index].trimEnd())
        if (!match || /\d/.test(match[1]) !== ordered) break
        items.push(parseInline(match[2]))
        index += 1
      }
      blocks.push({ type: 'list', ordered, items })
      continue
    }

    const paragraph = [line.trim()]
    index += 1
    while (index < lines.length && lines[index].trim() && !isBlockBoundary(lines[index])) {
      paragraph.push(lines[index].trimEnd())
      index += 1
    }
    blocks.push({ type: 'paragraph', inline: parseInline(paragraph.join('\n')) })
  }

  return blocks
}
