/**
 * Turn the public downtime report into the 30 local calendar-day blocks the strip draws.
 *
 * The API supplies UTC instants and a window starting at local midnight. A day's colour
 * must reflect only the part of each incident that falls inside that day, so incidents are
 * clipped at local-day boundaries before their durations are summed. Building each day
 * from local date parts (rather than adding 24 hours) keeps the boundaries correct across
 * daylight-saving changes.
 */
const MINUTE_MS = 60 * 1000
const HOUR_MS = 60 * MINUTE_MS

export const SEVERITY_BANDS = Object.freeze([
  { level: 1, thresholdMs: 5 * MINUTE_MS, label: '≤ 5m' },
  { level: 2, thresholdMs: 30 * MINUTE_MS, label: '≤ 30m' },
  { level: 3, thresholdMs: 2 * HOUR_MS, label: '≤ 2h' },
  { level: 4, thresholdMs: 6 * HOUR_MS, label: '≤ 6h' },
  { level: 5, thresholdMs: Infinity, label: '> 6h' }
])

export function severityLevelFor(downtimeMs) {
  if (!(downtimeMs > 0)) return 0
  return SEVERITY_BANDS.find((band) => downtimeMs <= band.thresholdMs)?.level ?? 5
}

function mergeDuration(intervals) {
  if (!intervals.length) return 0

  const ordered = [...intervals].sort((a, b) => a.start - b.start)
  let total = 0
  let currentStart = ordered[0].start
  let currentEnd = ordered[0].end

  for (const interval of ordered.slice(1)) {
    if (interval.start <= currentEnd) {
      currentEnd = Math.max(currentEnd, interval.end)
    } else {
      total += currentEnd - currentStart
      currentStart = interval.start
      currentEnd = interval.end
    }
  }

  return total + currentEnd - currentStart
}

function localDateKey(date) {
  const month = String(date.getMonth() + 1).padStart(2, '0')
  const day = String(date.getDate()).padStart(2, '0')
  return `${date.getFullYear()}-${month}-${day}`
}

/**
 * Build one object per local day, oldest first.
 *
 * @param {object} options
 * @param {Array<{id:number,startIso:string,endIso:string,reason:string}>} options.events
 * @param {string} options.windowStart ISO instant of the first local midnight
 * @param {string} options.windowEnd ISO instant of the report's end (normally now)
 * @param {number} options.dayCount number of calendar days to draw
 */
export function buildDowntimeDays({ events, windowStart, windowEnd, dayCount }) {
  const firstDay = new Date(windowStart)
  const end = new Date(windowEnd)
  const count = Math.floor(Number(dayCount) || 0)
  if (Number.isNaN(firstDay.getTime()) || Number.isNaN(end.getTime()) || count < 1) {
    return []
  }

  const incidents = (Array.isArray(events) ? events : [])
    .map((event) => ({
      id: event.id,
      reason: event.reason || '',
      start: new Date(event.startIso),
      end: new Date(event.endIso)
    }))
    .filter(
      (event) =>
        !Number.isNaN(event.start.getTime()) &&
        !Number.isNaN(event.end.getTime()) &&
        event.end > event.start
    )
    .sort((a, b) => a.start - b.start)

  const windowStartMs = firstDay.getTime()
  const windowEndMs = end.getTime()
  const days = []

  for (let offset = 0; offset < count; offset += 1) {
    const start = new Date(
      firstDay.getFullYear(),
      firstDay.getMonth(),
      firstDay.getDate() + offset
    )
    const next = new Date(
      firstDay.getFullYear(),
      firstDay.getMonth(),
      firstDay.getDate() + offset + 1
    )
    const dayStartMs = start.getTime()
    const dayEndMs = next.getTime()
    const clipStartMs = Math.max(dayStartMs, windowStartMs)
    const clipEndMs = Math.min(dayEndMs, windowEndMs)

    const segments = []
    if (clipEndMs > clipStartMs) {
      for (const incident of incidents) {
        const segmentStart = Math.max(incident.start.getTime(), clipStartMs)
        const segmentEnd = Math.min(incident.end.getTime(), clipEndMs)
        if (segmentEnd <= segmentStart) continue

        segments.push({
          id: incident.id,
          reason: incident.reason,
          start: segmentStart,
          end: segmentEnd,
          durationMs: segmentEnd - segmentStart
        })
      }
    }

    const downtimeMs = mergeDuration(
      segments.map((segment) => ({ start: segment.start, end: segment.end }))
    )

    days.push({
      key: localDateKey(start),
      start,
      end: next,
      downtimeMs,
      level: severityLevelFor(downtimeMs),
      segments
    })
  }

  return days
}

const timeFormatter = new Intl.DateTimeFormat('en-US', {
  hour: 'numeric',
  minute: '2-digit'
})
const dayLabelFormatter = new Intl.DateTimeFormat('en-US', {
  weekday: 'long',
  month: 'long',
  day: 'numeric',
  year: 'numeric'
})
const shortDateFormatter = new Intl.DateTimeFormat('en-US', {
  month: 'short',
  day: 'numeric'
})

export const formatTime = (date) => timeFormatter.format(date)
export const formatDayLabel = (date) => dayLabelFormatter.format(date)
export const formatShortDate = (date) => shortDateFormatter.format(date)

/** A compact duration with at most two units, e.g. "45s", "12m 30s", "3h 12m", "2d 4h". */
export function formatDuration(durationMs) {
  const totalSeconds = Math.round(Math.max(0, durationMs) / 1000)
  if (totalSeconds < 60) return `${Math.max(1, totalSeconds)}s`

  const minutes = Math.floor(totalSeconds / 60)
  const seconds = totalSeconds % 60
  if (minutes < 60) return seconds ? `${minutes}m ${seconds}s` : `${minutes}m`

  const hours = Math.floor(minutes / 60)
  const remainingMinutes = minutes % 60
  if (hours < 24) {
    return remainingMinutes ? `${hours}h ${remainingMinutes}m` : `${hours}h`
  }

  const days = Math.floor(hours / 24)
  const remainingHours = hours % 24
  return remainingHours ? `${days}d ${remainingHours}h` : `${days}d`
}

/** The time range of one incident's overlapping part inside a day. */
export function formatSegmentRange(day, segment) {
  const startsAtDayStart = segment.start <= day.start.getTime()
  const endsAtDayEnd = segment.end >= day.end.getTime()

  if (startsAtDayStart && endsAtDayEnd) return 'All day'

  const start = formatTime(new Date(segment.start))
  if (endsAtDayEnd) return `${start} – midnight`
  return `${start} – ${formatTime(new Date(segment.end))}`
}
