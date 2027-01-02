import test from 'node:test'
import assert from 'node:assert/strict'
import {
  buildDowntimeDays,
  formatDuration,
  formatSegmentRange,
  severityLevelFor
} from './downtime.js'

const local = (year, month, day, hour = 0, minute = 0) =>
  new Date(year, month - 1, day, hour, minute)
const iso = (date) => date.toISOString()

test('builds one block per day, oldest first, with no downtime by default', () => {
  const days = buildDowntimeDays({
    events: [],
    windowStart: iso(local(2027, 1, 1)),
    windowEnd: iso(local(2027, 1, 4)),
    dayCount: 3
  })

  assert.equal(days.length, 3)
  assert.deepEqual(
    days.map((day) => day.key),
    ['2027-01-01', '2027-01-02', '2027-01-03']
  )
  assert.ok(days.every((day) => day.downtimeMs === 0 && day.level === 0))
  assert.ok(days.every((day) => day.segments.length === 0))
})

test('splits an incident at local midnight and clips it to the window', () => {
  const days = buildDowntimeDays({
    events: [
      {
        id: 1,
        reason: 'site unreachable',
        startIso: iso(local(2026, 12, 31, 23, 30)),
        endIso: iso(local(2027, 1, 2, 0, 30))
      }
    ],
    windowStart: iso(local(2027, 1, 1)),
    windowEnd: iso(local(2027, 1, 3)),
    dayCount: 2
  })

  assert.equal(days.length, 2)
  assert.equal(days[0].downtimeMs, 24 * 60 * 60 * 1000)
  assert.equal(days[1].downtimeMs, 30 * 60 * 1000)
  assert.equal(days[0].segments[0].start, local(2027, 1, 1).getTime())
  assert.equal(days[0].segments[0].end, local(2027, 1, 2).getTime())
  assert.equal(days[0].level, 5)
})

test('counts overlapping incidents once when assigning severity', () => {
  const windowStart = local(2027, 1, 1)
  const days = buildDowntimeDays({
    events: [
      {
        id: 1,
        reason: 'site unreachable',
        startIso: iso(local(2027, 1, 1, 10, 0)),
        endIso: iso(local(2027, 1, 1, 10, 30))
      },
      {
        id: 2,
        reason: 'site unreachable',
        startIso: iso(local(2027, 1, 1, 10, 15)),
        endIso: iso(local(2027, 1, 1, 10, 45))
      }
    ],
    windowStart: iso(windowStart),
    windowEnd: iso(local(2027, 1, 2)),
    dayCount: 1
  })

  // The union is 45 minutes, not the 60 minutes you get by adding both records.
  assert.equal(days[0].downtimeMs, 45 * 60 * 1000)
  assert.equal(days[0].segments.length, 2)
  assert.equal(days[0].level, 3)
})

test('a full local day is described as All day', () => {
  const days = buildDowntimeDays({
    events: [
      {
        id: 1,
        reason: 'site unreachable',
        startIso: iso(local(2027, 1, 1)),
        endIso: iso(local(2027, 1, 2))
      }
    ],
    windowStart: iso(local(2027, 1, 1)),
    windowEnd: iso(local(2027, 1, 2)),
    dayCount: 1
  })

  assert.equal(formatSegmentRange(days[0], days[0].segments[0]), 'All day')
})

test('severity bands change at the documented thresholds', () => {
  assert.equal(severityLevelFor(0), 0)
  assert.equal(severityLevelFor(1), 1)
  assert.equal(severityLevelFor(5 * 60 * 1000), 1)
  assert.equal(severityLevelFor(5 * 60 * 1000 + 1), 2)
  assert.equal(severityLevelFor(30 * 60 * 1000), 2)
  assert.equal(severityLevelFor(30 * 60 * 1000 + 1), 3)
  assert.equal(severityLevelFor(2 * 60 * 60 * 1000), 3)
  assert.equal(severityLevelFor(2 * 60 * 60 * 1000 + 1), 4)
  assert.equal(severityLevelFor(6 * 60 * 60 * 1000), 4)
  assert.equal(severityLevelFor(6 * 60 * 60 * 1000 + 1), 5)
})

test('durations read as at most two units', () => {
  assert.equal(formatDuration(45 * 1000), '45s')
  assert.equal(formatDuration(5 * 60 * 1000), '5m')
  assert.equal(formatDuration(12 * 60 * 1000 + 30 * 1000), '12m 30s')
  assert.equal(formatDuration(3 * 60 * 60 * 1000 + 12 * 60 * 1000), '3h 12m')
  assert.equal(formatDuration(2 * 24 * 60 * 60 * 1000 + 4 * 60 * 60 * 1000), '2d 4h')
})
