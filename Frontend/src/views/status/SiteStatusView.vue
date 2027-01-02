<template>
  <div
    class="status-view"
    :class="{ 'is-revealed': revealed }"
    :inert="!revealed"
    :aria-hidden="!revealed"
  >
    <header class="status-header">
      <div>
        <h1 class="status-title">Site status</h1>
        <p class="status-lead">
          Availability recorded over the last {{ dayCount }} days.
          <span v-if="asOf" class="status-as-of">As of {{ asOf }}.</span>
        </p>
      </div>
      <RouterLink :to="{ name: 'login-register' }" class="back-link">
        <svg
          viewBox="0 0 24 24"
          width="14"
          height="14"
          fill="none"
          stroke="currentColor"
          stroke-width="1.7"
          stroke-linecap="round"
          stroke-linejoin="round"
          aria-hidden="true"
        >
          <path d="M19 12H5" />
          <path d="m11 6-6 6 6 6" />
        </svg>
        <span>Back to sign in</span>
      </RouterLink>
    </header>

    <div class="status-grid">
      <section class="availability-panel" aria-labelledby="availability-heading">
        <div class="panel-heading">
          <h2 id="availability-heading">Daily availability</h2>
          <p>Hover or tap for details</p>
        </div>

        <div v-if="state === 'loading'" class="status-loading" aria-live="polite">
          <div class="skeleton-strip" aria-hidden="true">
            <span v-for="index in 30" :key="index"></span>
          </div>
          <p>Loading availability…</p>
        </div>

        <div v-else-if="state === 'error'" class="status-error" role="alert">
          <p>{{ errorMessage }}</p>
          <button type="button" class="retry-button" @click="loadStatus">Try again</button>
        </div>

        <template v-else>
          <DowntimeStrip :days="days" />
          <p v-if="summary" class="availability-summary">{{ summary }}</p>
        </template>
      </section>

      <aside class="availability-notice" aria-labelledby="availability-notice-heading">
        <h2 id="availability-notice-heading">A note on availability</h2>
        <p>{{ AVAILABILITY_NOTICE_BEFORE }}<strong>{{ AVAILABILITY_NOTICE_EMPHASIS }}</strong>{{ AVAILABILITY_NOTICE_AFTER }}</p>
      </aside>
    </div>
  </div>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'
import { RouterLink } from 'vue-router'
import apiClient from '@/api/client'
import DowntimeStrip from '@/components/DowntimeStrip.vue'
import { buildDowntimeDays } from '@/utils/downtime'

defineProps({
  revealed: { type: Boolean, default: false }
})

// Exact wording requested by the conference organisers. Split around the one emphasised
// clause, with the spaces kept in the strings so the rendered sentence is unchanged.
const AVAILABILITY_NOTICE_BEFORE =
  'We cannot guarantee that MUNSTer will remain stable at all times. Our school occasionally experiences issues with network reliability and blackouts, which may cause service outages. We recommend that you '
const AVAILABILITY_NOTICE_EMPHASIS =
  'complete all pre-conference requirements as soon as possible'
const AVAILABILITY_NOTICE_AFTER =
  '. Delegates, please avoid submitting position papers just before the deadline. If the site crashes or loads slowly during that time, do not expect an extension.'

const state = ref('loading')
const errorMessage = ref('')
const report = ref(null)

const browserTimeZone =
  Intl.DateTimeFormat().resolvedOptions().timeZone || 'UTC'

const dayCount = computed(() => report.value?.windowDays || 30)

const days = computed(() => {
  if (!report.value) return []
  return buildDowntimeDays({
    events: report.value.events,
    windowStart: report.value.windowStart,
    windowEnd: report.value.windowEnd,
    dayCount: report.value.windowDays
  })
})

const asOf = computed(() => {
  if (!report.value?.generatedAt) return ''
  const date = new Date(report.value.generatedAt)
  if (Number.isNaN(date.getTime())) return ''
  return new Intl.DateTimeFormat('en-US', {
    month: 'short',
    day: 'numeric',
    hour: 'numeric',
    minute: '2-digit'
  }).format(date)
})

const summary = computed(() => {
  if (state.value !== 'ready' || days.value.length === 0) return ''
  const affected = days.value.filter((day) => day.downtimeMs > 0).length
  if (affected === 0) return 'No detected downtime in this period.'
  const noun = affected === 1 ? 'day' : 'days'
  return `Downtime was recorded on ${affected} ${noun} in this period.`
})

const loadStatus = async () => {
  state.value = 'loading'
  errorMessage.value = ''

  try {
    const response = await apiClient.get('/status/downtime', {
      params: { tz: browserTimeZone },
      suppressErrorToast: true
    })
    report.value = response.data
    state.value = 'ready'
  } catch {
    errorMessage.value =
      'Availability data could not be loaded right now. Please try again.'
    state.value = 'error'
  }
}

onMounted(loadStatus)
</script>

<style scoped>
.status-view {
  position: relative;
  z-index: 1;
  width: 100%;
  max-width: 1080px;
  opacity: 0;
  transform: translateY(10px);
  transition:
    opacity 0.55s ease,
    transform 0.55s cubic-bezier(0.22, 0.61, 0.36, 1);
}

.status-view.is-revealed {
  opacity: 1;
  transform: none;
}

.status-header {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 24px;
  margin-bottom: clamp(24px, 3vw, 36px);
  padding-bottom: 18px;
  border-bottom: 1px solid var(--rule);
}

.status-title {
  margin: 0;
  color: var(--ink);
  font-family: var(--font-serif);
  font-size: clamp(1.85rem, 4vw, 2.55rem);
  font-weight: 700;
  letter-spacing: 0.01em;
  line-height: 1.08;
}

.status-lead {
  margin: 10px 0 0;
  color: var(--ink-soft);
  font-size: 1rem;
  line-height: 1.6;
}

.status-as-of {
  margin-left: 4px;
  color: var(--ink-faint);
  white-space: nowrap;
}

.back-link {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  flex: none;
  margin-top: 4px;
  padding: 4px 0 5px;
  border-bottom: 1px solid transparent;
  color: var(--ink-soft);
  font-size: 0.9rem;
  font-weight: 500;
  letter-spacing: 0.02em;
  text-decoration: none;
  white-space: nowrap;
  transition:
    color 0.2s ease,
    border-color 0.2s ease;
}

.back-link:hover {
  border-bottom-color: var(--gold);
  color: var(--ink);
}

.back-link:focus-visible {
  outline: 2px solid #009ddb;
  outline-offset: 4px;
  border-radius: 3px;
}

.status-grid {
  display: grid;
  grid-template-columns: minmax(0, 1.65fr) minmax(270px, 0.85fr);
  gap: clamp(28px, 4.5vw, 52px);
  align-items: start;
}

.availability-panel {
  min-width: 0;
}

.panel-heading h2 {
  margin: 0;
  color: var(--ink-faint);
  font-family: var(--font-serif);
  font-size: 0.86rem;
  font-weight: 700;
  letter-spacing: 0.17em;
  line-height: 1.35;
  text-transform: uppercase;
}

.panel-heading p {
  margin: 8px 0 20px;
  color: var(--ink-soft);
  font-size: 0.94rem;
  line-height: 1.55;
}

.availability-summary {
  margin: 18px 0 0;
  color: var(--ink-soft);
  font-size: 0.95rem;
  line-height: 1.55;
}

.availability-notice {
  padding: 24px 26px 26px;
  border: 1px solid rgba(3, 4, 94, 0.14);
  border-radius: 4px;
  background: linear-gradient(
    180deg,
    rgba(255, 253, 246, 0.86) 0%,
    rgba(255, 253, 246, 0.48) 100%
  );
  box-shadow: 0 22px 38px -36px rgba(3, 4, 94, 0.55);
}

.availability-notice h2 {
  margin: 0 0 12px;
  color: var(--ink-faint);
  font-family: var(--font-serif);
  font-size: 0.84rem;
  font-weight: 700;
  letter-spacing: 0.16em;
  line-height: 1.4;
  text-transform: uppercase;
}

.availability-notice p {
  margin: 0;
  color: var(--ink-soft);
  font-size: 1rem;
  line-height: 1.7;
  text-wrap: pretty;
}

.availability-notice p strong {
  font-weight: 700;
}

.status-loading p {
  margin: 16px 0 0;
  color: var(--ink-soft);
  font-size: 0.95rem;
}

.skeleton-strip {
  display: grid;
  grid-auto-flow: column;
  grid-auto-columns: minmax(0, 1fr);
  gap: 4px;
  padding: 4px 2px;
}

.skeleton-strip span {
  height: clamp(28px, 3.3vw, 36px);
  border-radius: 6px;
  background-color: rgba(3, 4, 94, 0.09);
  animation: skeleton-pulse 1.5s ease-in-out infinite alternate;
}

.skeleton-strip span:nth-child(3n + 1) {
  animation-delay: 0.18s;
}

.skeleton-strip span:nth-child(3n + 2) {
  animation-delay: 0.36s;
}

@keyframes skeleton-pulse {
  to {
    opacity: 0.42;
  }
}

.status-error {
  padding: 17px 19px;
  border: 1px solid rgba(180, 35, 24, 0.22);
  border-left: 3px solid #b42318;
  border-radius: 3px;
  background-color: rgba(180, 35, 24, 0.045);
}

.status-error p {
  margin: 0;
  color: #7a1d14;
  font-size: 0.96rem;
  line-height: 1.55;
}

.retry-button {
  margin-top: 12px;
  padding: 8px 15px;
  border: 1px solid rgba(3, 4, 94, 0.45);
  border-radius: 3px;
  background-color: transparent;
  color: var(--ink);
  font-size: 0.78rem;
  font-weight: 700;
  letter-spacing: 0.12em;
  text-transform: uppercase;
  cursor: pointer;
  transition:
    background-color 0.2s ease,
    color 0.2s ease;
}

.retry-button:hover {
  background-color: var(--ink);
  color: #fff9e6;
}

.retry-button:focus-visible {
  outline: 2px solid #009ddb;
  outline-offset: 3px;
}

@media (max-width: 900px) {
  .status-grid {
    grid-template-columns: 1fr;
    gap: 30px;
  }

  .availability-notice {
    max-width: none;
  }
}

@media (max-width: 640px) {
  .status-header {
    gap: 16px;
  }

  .back-link {
    margin-top: 2px;
  }

  .availability-notice {
    padding: 22px 20px 24px;
  }
}

@media (max-width: 460px) {
  .status-header {
    align-items: flex-start;
    flex-direction: column-reverse;
    gap: 12px;
  }

  .back-link {
    margin-top: 0;
  }
}

@media (prefers-reduced-motion: reduce) {
  .status-view {
    opacity: 1;
    transform: none;
    transition: none;
  }

  .skeleton-strip span {
    animation: none;
  }
}
</style>
