<template>
<!-- LOG & EXPORT ACTIONS -->
<div class="section-card">
  <h2>Data & Log Exports</h2>
  <div class="action-buttons-grid">
    <button class="btn-action" @click="downloadFile('/admin/logs/business.txt', 'business-log.txt')">
      <AppIcon name="file" :size="17" />
      <span>Download Business Log (.txt)</span>
    </button>
    <button class="btn-action" @click="downloadFile('/admin/logs/technology.txt', 'technology-log.txt')">
      <AppIcon name="tools" :size="17" />
      <span>Download Technology Log (.txt)</span>
    </button>
    <button class="btn-action btn-export" @click="downloadFile('/admin/export/database.csv', 'database-export.csv')">
      <AppIcon name="chart" :size="17" />
      <span>Export Database (.csv)</span>
    </button>
  </div>
</div>

<!-- METRICS GRID: DELEGATES ON THE LEFT; STORAGE AND TRAFFIC STACK ON THE RIGHT -->
<div class="metrics-grid">
  <!-- DELEGATE COUNTS -->
  <div class="section-card">
    <h2>Delegate Distribution</h2>
    <div class="total-badge">
      <span>Total Delegates</span>
      <strong>{{ totalDelegates }}</strong>
    </div>
    <p v-if="hasDoubleDelegation" class="count-note">
      Double-delegation committees are counted per person: each sign-in represents two
      delegates.
    </p>
    <div class="committee-list">
      <div
        v-for="item in committeeCounts"
        :key="item.committee"
        class="committee-item"
      >
        <span class="committee-name">
          {{ item.committee }}
          <span v-if="item.doubleDelegation" class="double-badge">Double</span>
        </span>
        <span class="committee-count">{{ item.count }} delegates</span>
      </div>
    </div>
  </div>

  <!-- STORAGE CAPACITY -->
  <div class="section-card">
    <h2>Server Storage</h2>
    <div class="storage-info">
      <div class="storage-values">
        <span>Disk Space Used</span>
        <strong>{{ storage.usedGb }} GB / {{ storage.totalGb }} GB</strong>
      </div>
      <div class="progress-bar-bg">
        <div
          class="progress-bar-fill"
          :style="{ width: storagePercentage + '%' }"
          :class="{ warning: storagePercentage > 80 }"
        ></div>
      </div>
      <div class="percentage-label">{{ storagePercentage }}% used</div>
    </div>
  </div>

<!-- TRAFFIC & LOGIN COUNTS -->
<div class="section-card">
  <div class="card-header-action downtime-head">
    <h2>Traffic &amp; Logins</h2>
    <select
      v-model="trafficTimeZone"
      class="text-input downtime-zone"
      aria-label="Traffic time zone"
      @change="loadStats"
    >
      <option v-for="zone in TIME_ZONES" :key="zone.value" :value="zone.value">
        {{ zone.label }}
      </option>
    </select>
  </div>
  <p class="section-desc">
    Page views and successful logins since this release was deployed. Admin pages are not
    counted. Days and "today" are grouped in {{ trafficTimeZoneLabel }}.
  </p>

  <div class="traffic-summary">
    <div class="traffic-tile">
      <span>Total Visits</span>
      <strong>{{ traffic.totalVisits }}</strong>
    </div>
    <div class="traffic-tile">
      <span>Visits Today</span>
      <strong>{{ traffic.visitsToday }}</strong>
    </div>
    <div class="traffic-tile">
      <span>Unique Visitors Today</span>
      <strong>{{ traffic.uniqueVisitorsToday }}</strong>
    </div>
    <div class="traffic-tile">
      <span>Total Logins</span>
      <strong>{{ traffic.totalLogins }}</strong>
    </div>
    <div class="traffic-tile">
      <span>Logins Today</span>
      <strong>{{ traffic.loginsToday }}</strong>
    </div>
  </div>

  <div v-if="!hasTraffic" class="no-traffic">
    <AppIcon name="chart" />
    <span>No visits or logins have been recorded yet.</span>
  </div>

  <div v-else class="traffic-table-wrap">
    <table class="traffic-table">
      <thead>
        <tr>
          <th scope="col">Day</th>
          <th scope="col">Visits</th>
          <th scope="col">Unique</th>
          <th scope="col">Logins</th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="day in reversedTrafficDays" :key="day.date">
          <td>{{ formatTrafficDay(day.date) }}</td>
          <td>
            <div class="traffic-bar-row">
              <span>{{ day.visits }}</span>
              <div class="traffic-bar-track">
                <div
                  class="traffic-bar-fill"
                  :style="{ width: barWidth(day.visits, maxDailyVisits) }"
                ></div>
              </div>
            </div>
          </td>
          <td>{{ day.uniqueVisitors }}</td>
          <td>
            <div class="traffic-bar-row">
              <span>{{ day.logins }}</span>
              <div class="traffic-bar-track">
                <div
                  class="traffic-bar-fill logins"
                  :style="{ width: barWidth(day.logins, maxDailyLogins) }"
                ></div>
              </div>
            </div>
          </td>
        </tr>
      </tbody>
    </table>
  </div>
</div>
</div>

<!-- DOWNTIME INCIDENT TIMELINE (PAST 7 DAYS) -->
<div class="section-card">
  <div class="card-header-action downtime-head">
    <h2>Site Downtime Log (Past 7 Days)</h2>
    <select
      v-if="downtimeEvents.length"
      v-model="selectedTimeZone"
      class="text-input downtime-zone"
      aria-label="Downtime time zone"
    >
      <option v-for="zone in TIME_ZONES" :key="zone.value" :value="zone.value">
        {{ zone.label }}
      </option>
    </select>
  </div>
  <p class="section-desc">
    Periods when the published HTTP or HTTPS entrypoint did not reach a healthy API and
    database are listed here. "Monitoring restarted" means the monitor itself was not
    running, so the site's state for that window is unknown.
  </p>

  <div v-if="downtimeEvents.length === 0" class="no-downtime">
    <AppIcon name="check" />
    <span>No downtime incidents were recorded in the past 7 days.</span>
  </div>

  <template v-else>
    <!-- Only the most recent incidents are rendered: this is a read of the log, not the
         log itself, which stays complete on disk. -->
    <p v-if="hiddenDowntimeCount > 0" class="downtime-note">
      Only the {{ DOWNTIME_DISPLAY_LIMIT }} most recent incidents are shown, out of
      {{ downtimeEvents.length }} recorded in the past 7 days.
    </p>

    <div class="timeline-list">
      <div
        v-for="event in localizedDowntimeEvents"
        :key="event.id"
        class="timeline-item"
      >
        <div class="timeline-content">
          <div class="timeline-time">
            <strong>{{ event.startTime }}</strong> to <strong>{{ event.endTime }}</strong>
          </div>
          <div class="timeline-details">
            <span class="duration-badge">Duration: {{ event.duration }}</span>
            <span class="reason-text">{{ event.reason }}</span>
          </div>
        </div>
      </div>
    </div>
  </template>
</div>
</template>

<script setup>
import AppIcon from '@/components/AppIcon.vue'
import { computed, onMounted, ref } from 'vue'
import apiClient from '@/api/client'
import { useToastStore } from '@/stores/toast'

const toastStore = useToastStore()

// ---------- Diagnostics state ----------
const totalDelegates = ref(0)
const committeeCounts = ref([])
const storage = ref({ usedGb: 0, totalGb: 0 })
const downtimeEvents = ref([])
const traffic = ref({
  timeZone: 'UTC',
  totalVisits: 0,
  totalLogins: 0,
  visitsToday: 0,
  uniqueVisitorsToday: 0,
  loginsToday: 0,
  daily: []
})

// How many incidents the timeline renders. The API returns the whole 7-day window newest
// first (core.monitor.recent_outages reverses the log), so the first N are the last N.
// This is a display limit only: downtime.log keeps every incident on disk.
const DOWNTIME_DISPLAY_LIMIT = 10

const visibleDowntimeEvents = computed(() =>
  downtimeEvents.value.slice(0, DOWNTIME_DISPLAY_LIMIT)
)

// The API already reports counts of people, doubling double-delegation committees. This
// only decides whether the explanatory note is shown.
const hasDoubleDelegation = computed(() =>
  committeeCounts.value.some((entry) => entry.doubleDelegation)
)

const hiddenDowntimeCount = computed(() =>
  Math.max(0, downtimeEvents.value.length - DOWNTIME_DISPLAY_LIMIT)
)

// The API sends the log times already formatted in UTC ("Nov 24, 02:10 UTC"). The picker
// re-formats those instants for the viewer; UTC stays available as a reference.
const TIME_ZONES = [
  { value: 'America/New_York', label: 'Eastern (ET)' },
  { value: 'America/Chicago', label: 'Central (CT)' },
  { value: 'America/Denver', label: 'Mountain (MT)' },
  { value: 'America/Los_Angeles', label: 'Pacific (PT)' },
  { value: 'UTC', label: 'UTC' }
]

const localZone = Intl.DateTimeFormat().resolvedOptions().timeZone
const selectedTimeZone = ref(
  TIME_ZONES.some((zone) => zone.value === localZone) ? localZone : 'UTC'
)

// The traffic summary is aggregated into local days by the API, so changing this picker
// refetches the stats with the new zone. The downtime picker above only reformats times
// already present in the response. It starts on the same zone for a consistent first view.
const trafficTimeZone = ref(selectedTimeZone.value)
const trafficTimeZoneLabel = computed(
  () => TIME_ZONES.find((zone) => zone.value === trafficTimeZone.value)?.label || trafficTimeZone.value
)
const reversedTrafficDays = computed(() => [...traffic.value.daily].reverse())
const hasTraffic = computed(() => traffic.value.totalVisits > 0 || traffic.value.totalLogins > 0)
const maxDailyVisits = computed(() =>
  Math.max(1, ...traffic.value.daily.map((day) => day.visits))
)
const maxDailyLogins = computed(() =>
  Math.max(1, ...traffic.value.daily.map((day) => day.logins))
)
const barWidth = (value, max) => `${Math.round((value / max) * 100)}%`
const formatTrafficDay = (value) =>
  new Date(`${value}T12:00:00Z`).toLocaleDateString('en-US', {
    timeZone: 'UTC',
    weekday: 'short',
    month: 'short',
    day: 'numeric'
  })

const MONTHS = { Jan: 0, Feb: 1, Mar: 2, Apr: 3, May: 4, Jun: 5, Jul: 6, Aug: 7, Sep: 8, Oct: 9, Nov: 10, Dec: 11 }

// The display string has no year, so take the current UTC year and roll it back when the
// month/day would put a past incident slightly in the future (the New Year case).
const parseUtcDisplay = (value) => {
  const match = /^([A-Z][a-z]{2}) (\d{1,2}), (\d{2}):(\d{2}) UTC$/.exec(value || '')
  if (!match || MONTHS[match[1]] === undefined) return null
  const [, month, day, hour, minute] = match
  const now = Date.now()
  let stamp = Date.UTC(
    new Date().getUTCFullYear(), MONTHS[month], Number(day), Number(hour), Number(minute)
  )
  if (stamp > now + 36 * 60 * 60 * 1000) {
    stamp = Date.UTC(
      new Date().getUTCFullYear() - 1, MONTHS[month], Number(day), Number(hour), Number(minute)
    )
  }
  return new Date(stamp)
}

const inTimeZone = (value, zone) => {
  const date = parseUtcDisplay(value)
  if (!date) return value
  return new Intl.DateTimeFormat('en-US', {
    timeZone: zone,
    month: 'short',
    day: 'numeric',
    hour: 'numeric',
    minute: '2-digit',
    timeZoneName: 'short'
  }).format(date)
}

const localizedDowntimeEvents = computed(() =>
  visibleDowntimeEvents.value.map((event) => ({
    ...event,
    startTime: inTimeZone(event.startTime, selectedTimeZone.value),
    endTime: inTimeZone(event.endTime, selectedTimeZone.value)
  }))
)

const storagePercentage = computed(() => {
  if (!storage.value.totalGb) return 0
  return Number(((storage.value.usedGb / storage.value.totalGb) * 100).toFixed(1))
})

// ---------- Diagnostics helpers ----------
// Fetches secure files/logs as a blob and hands them to the browser as a download.
const downloadFile = async (endpoint, fileName) => {
  try {
    const response = await apiClient.get(endpoint, {
      responseType: 'blob' // Essential for binary/text file downloads
    })

    const blob = new Blob([response.data])
    const url = window.URL.createObjectURL(blob)
    const anchor = document.createElement('a')
    anchor.href = url
    anchor.download = fileName
    document.body.appendChild(anchor)
    anchor.click()
    document.body.removeChild(anchor)
    window.URL.revokeObjectURL(url)
  } catch (error) {
    toastStore.showToast(`Could not download ${fileName}.`, 'error')
  }
}

// Loaded on entry and again when the traffic time zone changes.
const loadStats = async () => {
  try {
    const response = await apiClient.get('/admin/dashboard-stats', {
      params: { tz: trafficTimeZone.value }
    })

    totalDelegates.value = response.data.totalDelegates
    committeeCounts.value = response.data.committeeCounts
    storage.value = response.data.storage
    downtimeEvents.value = response.data.downtimeEvents
    traffic.value = response.data.traffic
  } catch (error) {
    // Backend errors will automatically pop up via your global toast store!
  }
}

onMounted(loadStats)

</script>
