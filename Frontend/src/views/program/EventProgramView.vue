<template>
  <div class="event-program-page">
    <!-- PLATFORM: the same capsule the delegate dashboard carries. The public view swaps
         the session controls for a way back to the sign-in screen. -->
    <PlatformBar public-view />

    <main v-if="program" class="program">
      <!-- CONFERENCE NAME: the large title that anchors the top left of the page. -->
      <header class="program-heading">
        <h1 class="program-conference">{{ program.conferenceName }}</h1>
      </header>

      <!-- The board is built from data rows, so every text section uses the same markup:
           optional top image, title, text, optional member list, optional bottom image. -->
      <template v-for="row in boardRows" :key="row.key">
        <!-- TEXT ROW: the Secretary General's letter, special thanks and the directors
             on the first row; guest speaker, fundraiser and important notes on the
             second. -->
        <div
          v-if="row.kind === 'text'"
          class="card-row card-row--three"
          :class="row.className"
        >
          <section
            v-for="(section, index) in row.sections"
            :key="index"
            :id="section === program.importantNotes ? 'important-notes' : undefined"
            class="panel text-panel"
          >
            <h2 class="panel-title rich" v-html="rich(section.title)"></h2>
            <img
              v-if="section.topImage?.url"
              :src="apiAssetUrl(section.topImage.url)"
              :alt="section.topImage.alt || ''"
              class="panel-image"
              loading="lazy"
              decoding="async"
            />

            <p v-if="section.body" class="prose rich" v-html="rich(section.body)"></p>

            <ul v-if="visibleMembers(section.members).length" class="member-list">
              <li
                v-for="(member, memberIndex) in visibleMembers(section.members)"
                :key="memberIndex"
                class="member-row"
              >
                <span
                  v-if="member.name"
                  class="member-name rich"
                  v-html="rich(member.name)"
                ></span>
                <span
                  v-if="member.role"
                  class="member-role rich"
                  v-html="rich(member.role)"
                ></span>
              </li>
            </ul>

            <img
              v-if="section.bottomImage?.url"
              :src="apiAssetUrl(section.bottomImage.url)"
              :alt="section.bottomImage.alt || ''"
              class="panel-image"
              loading="lazy"
              decoding="async"
            />
          </section>
        </div>

        <!-- SCHEDULE + MAP: the two days stack on the left, the committee map takes the
             larger share on the right. -->
        <div
          v-else-if="row.kind === 'schedule-map'"
          class="card-row card-row--schedule-map"
        >
          <div id="timeline" class="schedule-stack">
            <section
              v-for="(day, index) in program.schedule"
              :key="index"
              class="panel panel-day"
            >
              <header class="day-heading">
                <h2 class="panel-title rich" v-html="rich(day.title)"></h2>
                <span v-if="day.date" class="day-date rich" v-html="rich(day.date)"></span>
              </header>
              <img
                v-if="day.topImage?.url"
                :src="apiAssetUrl(day.topImage.url)"
                :alt="day.topImage.alt || ''"
                class="panel-image"
                loading="lazy"
                decoding="async"
              />

              <ol class="schedule-list">
                <li
                  v-for="(item, itemIndex) in day.items"
                  :key="itemIndex"
                  class="schedule-row"
                >
                  <span class="schedule-time">{{ item.time }}</span>
                  <span class="schedule-body">
                    <span class="schedule-title">{{ item.title }}</span>
                    <span v-if="item.location" class="schedule-meta">{{ item.location }}</span>
                  </span>
                </li>
              </ol>

              <img
                v-if="day.bottomImage?.url"
                :src="apiAssetUrl(day.bottomImage.url)"
                :alt="day.bottomImage.alt || ''"
                class="panel-image"
                loading="lazy"
                decoding="async"
              />
            </section>
          </div>

          <section id="committee-map" class="panel panel-map">
            <header class="map-heading">
              <h2 class="panel-title">{{ committeeMap.title }}</h2>
              <div v-if="committees.length" class="committee-picker">
                <select
                  v-model="selectedCommittee"
                  class="committee-select"
                  aria-label="Committee name"
                >
                  <option
                    v-for="committee in committees"
                    :key="committee.name"
                    :value="committee.name"
                  >
                    {{ committee.name }}
                  </option>
                </select>
              </div>
            </header>

            <Teleport to="body" :disabled="!mapExpanded">
            <div
              ref="mapStage"
              class="map-stage"
              :class="{ 'is-expanded': mapExpanded }"
              :role="mapExpanded ? 'dialog' : undefined"
              :aria-modal="mapExpanded ? 'true' : undefined"
              :aria-label="mapExpanded ? 'Committee map full screen' : undefined"
            >
              <img
                v-if="activeCommittee?.image?.url"
                :src="apiAssetUrl(activeCommittee.image.url)"
                :alt="activeCommittee.image.alt || activeCommittee.name"
                class="committee-map-image"
                loading="lazy"
                decoding="async"
              />
              <div
                v-else
                class="map-placeholder"
                role="img"
                :aria-label="committeeMap.placeholder"
              >
                <svg
                  viewBox="0 0 24 24"
                  fill="none"
                  stroke="currentColor"
                  stroke-width="1.5"
                  stroke-linecap="round"
                  stroke-linejoin="round"
                  aria-hidden="true"
                >
                  <path d="M12 21s7-5.4 7-11.2a7 7 0 1 0-14 0C5 15.6 12 21 12 21Z" />
                  <circle cx="12" cy="9.8" r="2.4" />
                </svg>
                <strong>
                  {{ activeCommittee ? `${activeCommittee.name} map placeholder` : 'Interactive map placeholder' }}
                </strong>
                <span>{{ committeeMap.placeholder }}</span>
              </div>
              <button
                v-if="mapExpanded"
                type="button"
                class="map-close"
                aria-label="Close full screen"
                @click="closeMapFullscreen"
              >
                <svg viewBox="0 0 24 24" width="22" height="22" fill="none"
                     stroke="currentColor" stroke-width="1.9" stroke-linecap="round"
                     aria-hidden="true">
                  <path d="m6 6 12 12M18 6 6 18" />
                </svg>
              </button>
              <span v-if="mapExpanded" class="map-rotate-hint" aria-hidden="true">
                Rotate your device for the widest view
              </span>
            </div>
            </Teleport>
            <div class="map-actions">
              <button
                v-if="activeCommittee?.image?.url"
                type="button"
                class="committee-map-link map-fullscreen-button"
                @click="openMapFullscreen"
              >
                <svg viewBox="0 0 24 24" width="15" height="15" fill="none"
                     stroke="currentColor" stroke-width="1.7" stroke-linecap="round"
                     stroke-linejoin="round" aria-hidden="true">
                  <path d="M4 9V4h5M20 9V4h-5M4 15v5h5M20 15v5h-5" />
                </svg>
                Full screen
              </button>
              <a
                v-if="safeHref(activeCommittee?.pingUrl)"
                :href="safeHref(activeCommittee.pingUrl)"
                class="committee-map-link"
                target="_blank"
                rel="noopener noreferrer"
              >
                Open in GPS
                <svg class="link-arrow" viewBox="0 0 24 24" fill="none"
                     stroke="currentColor" stroke-width="1.8" stroke-linecap="round"
                     stroke-linejoin="round" aria-hidden="true">
                  <path d="M14 4h6v6" />
                  <path d="M20 4 10.5 13.5" />
                  <path d="M18 13v5a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h5" />
                </svg>
              </a>
            </div>
          </section>
        </div>

        <!-- RESTAURANT LIST: the full-width directory at the foot of the page. -->
        <section v-else class="panel panel-restaurants">
          <h2 class="panel-title rich" v-html="rich(program.restaurants.title)"></h2>
          <ul
            v-if="visibleRestaurants(program.restaurants.items).length"
            class="restaurant-list"
          >
            <li
              v-for="(restaurant, index) in visibleRestaurants(program.restaurants.items)"
              :key="index"
              class="restaurant-row"
            >
              <div class="restaurant-head">
                <h3
                  v-if="restaurant.name"
                  class="restaurant-name rich"
                  v-html="rich(restaurant.name)"
                ></h3>
                <a
                  v-if="safeHref(restaurant.pingUrl)"
                  :href="safeHref(restaurant.pingUrl)"
                  class="restaurant-link"
                  target="_blank"
                  rel="noopener noreferrer"
                >
                  Open in Maps
                  <svg class="link-arrow" viewBox="0 0 24 24" fill="none"
                       stroke="currentColor" stroke-width="1.8" stroke-linecap="round"
                       stroke-linejoin="round" aria-hidden="true">
                    <path d="M14 4h6v6" />
                    <path d="M20 4 10.5 13.5" />
                    <path d="M18 13v5a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h5" />
                  </svg>
                </a>
              </div>
              <p
                v-if="restaurant.description"
                class="restaurant-description rich"
                v-html="rich(restaurant.description)"
              ></p>
            </li>
          </ul>
          <p v-else class="restaurant-empty">
            No nearby restaurants have been added yet.
          </p>
        </section>
      </template>
    </main>

    <!-- MOBILE QUICK JUMP: a floating pill at the foot of the phone view. -->
    <nav v-if="program" class="jump-tabs" aria-label="Jump to section">
      <button type="button" class="jump-tab" @click="jumpTo('timeline')">Timeline</button>
      <button type="button" class="jump-tab" @click="jumpTo('committee-map')">Committee Map</button>
      <button type="button" class="jump-tab" @click="jumpTo('important-notes')">Important Notes</button>
    </nav>

    <!-- The page is data from the public Event Program route; show its load state rather
         than an empty board while that request is in flight or after it fails. -->
    <div v-else class="program-state">
      <p v-if="loading" class="program-state-text">Loading the event program…</p>
      <p v-else-if="notReleasedMessage" class="program-state-text">
        {{ notReleasedMessage }}
      </p>
      <template v-else>
        <p class="program-state-text">The event program could not be loaded.</p>
        <button type="button" class="program-retry" @click="loadProgram">Try again</button>
      </template>
    </div>
  </div>
</template>

<script setup>
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import apiClient from '@/api/client'
import PlatformBar from '@/components/PlatformBar.vue'
import { apiAssetUrl } from '@/utils/apiAsset'
import { safeHref } from '@/utils/url'
import { renderRichText } from '@/utils/richText'

const rich = renderRichText

// The whole page reads from this one object, filled by the public Event Program route.
const program = ref(null)
const loading = ref(true)
const notReleasedMessage = ref('')

const loadProgram = async () => {
  loading.value = true
  try {
    const response = await apiClient.get('/program')
    if (response.data?.released === false) {
      program.value = null
      notReleasedMessage.value = response.data.message || 'Program not released yet'
    } else {
      program.value = response.data
      notReleasedMessage.value = ''
    }
  } catch {
    // The global interceptor reports the failure; the page shows its retry state.
    program.value = null
    notReleasedMessage.value = ''
  } finally {
    loading.value = false
  }
}

onMounted(loadProgram)

// ---------- Mobile quick jump ----------
const jumpTo = (id) => {
  const target = document.getElementById(id)
  if (!target) return
  const reduced = window.matchMedia?.('(prefers-reduced-motion: reduce)').matches
  target.scrollIntoView({ behavior: reduced ? 'auto' : 'smooth', block: 'start' })
}

// ---------- Committee map full screen ----------
// The Fullscreen API is used where the browser supports it (desktop, Android); a fixed
// overlay provides the same view on iOS, which does not full-screen arbitrary elements.
const mapStage = ref(null)
const mapExpanded = ref(false)

const syncBodyScroll = () => {
  document.body.style.overflow = mapExpanded.value ? 'hidden' : ''
}

const openMapFullscreen = async () => {
  mapExpanded.value = true
  syncBodyScroll()
  const stage = mapStage.value
  try {
    if (stage?.requestFullscreen && !document.fullscreenElement) {
      await stage.requestFullscreen({ navigationUI: 'hide' })
      // A 1600 x 1000 map reads best horizontally; landscape lock is best-effort.
      await screen.orientation?.lock?.('landscape')
    }
  } catch {
    // The fixed overlay still gives a full-screen view without native full screen.
  }
}

const closeMapFullscreen = async () => {
  mapExpanded.value = false
  syncBodyScroll()
  try {
    await screen.orientation?.unlock?.()
  } catch {
    // Orientation lock is optional.
  }
  if (document.fullscreenElement) {
    try {
      await document.exitFullscreen()
    } catch {
      // Already out of full screen.
    }
  }
}

const handleFullscreenChange = () => {
  // The browser's own exit (Esc, gesture) also closes the overlay state.
  if (!document.fullscreenElement && mapExpanded.value) {
    mapExpanded.value = false
    syncBodyScroll()
  }
}

const handleMapKeydown = (event) => {
  if (event.key === 'Escape' && mapExpanded.value && !document.fullscreenElement) {
    closeMapFullscreen()
  }
}

document.addEventListener('fullscreenchange', handleFullscreenChange)
window.addEventListener('keydown', handleMapKeydown)

onBeforeUnmount(() => {
  document.removeEventListener('fullscreenchange', handleFullscreenChange)
  window.removeEventListener('keydown', handleMapKeydown)
  document.body.style.overflow = ''
})

// The board order is fixed; the sections inside each text row stay data-driven.
const boardRows = computed(() => {
  if (!program.value) return []
  return [
    {
      key: 'top',
      kind: 'text',
      className: 'card-row--top',
      sections: [
        program.value.letter,
        program.value.specialThanks,
        program.value.directors
      ]
    },
    { key: 'schedule-map', kind: 'schedule-map' },
    {
      key: 'secondary',
      kind: 'text',
      className: 'card-row--secondary',
      sections: [
        program.value.guestSpeaker,
        program.value.fundraiser,
        program.value.importantNotes
      ]
    },
    { key: 'restaurants', kind: 'restaurants' }
  ]
})

// The committee map shows the image for the committee picked in the dropdown.
const committeeMap = computed(
  () => program.value?.committeeMap || { title: '', placeholder: '', committees: [] }
)

const visibleMembers = (members = []) =>
  members.filter((member) => (member.name || '').trim() || (member.role || '').trim())

const visibleRestaurants = (items = []) =>
  items.filter(
    (item) =>
      (item.name || '').trim() ||
      (item.description || '').trim() ||
      (item.pingUrl || '').trim()
  )

const committees = computed(() => committeeMap.value.committees || [])
const selectedCommittee = ref('')
const activeCommittee = computed(
  () =>
    committees.value.find((committee) => committee.name === selectedCommittee.value) ||
    committees.value[0] ||
    null
)

watch(
  committees,
  (list) => {
    if (!list.some((committee) => committee.name === selectedCommittee.value)) {
      selectedCommittee.value = list[0]?.name || ''
    }
  },
  { immediate: true }
)
</script>

<style scoped>
/* ============================================================ PAGE ====== */
/* The same white page, type scale and tokens as the delegate dashboard. The content is
   wider than that page's board, and the platform bar follows it via the custom property
   below, so the two stay aligned on large screens. */
.event-program-page {
  --ink: #03045e;
  --ink-2: #232d5c;
  --muted: #63708c;
  --line: rgba(3, 4, 94, 0.09);
  --accent: #009ddb;
  --gold: #a38b00;
  --gap: clamp(12px, 1.15vw, 20px);
  --radius: 18px;
  --ease: cubic-bezier(0.22, 1, 0.36, 1);
  --font: var(--font-theme);
  --program-max-width: 1600px;
  /* PlatformBar reads this with a 1240px fallback, so only this page widens its header. */
  --platform-bar-max-width: var(--program-max-width);

  position: relative;
  isolation: isolate;
  box-sizing: border-box;
  display: flex;
  flex-direction: column;
  gap: var(--gap);
  min-height: 100svh;
  padding: clamp(16px, 2.1vw, 28px) clamp(16px, 2.6vw, 40px) clamp(20px, 2.4vw, 32px);
  color: var(--muted);
  font-family: var(--font);
  font-size: clamp(0.98rem, 1.05vw, 1.08rem);
  line-height: 1.55;
  letter-spacing: 0.005em;
  -webkit-font-smoothing: antialiased;
  -moz-osx-font-smoothing: grayscale;
  background: #ffffff;
}

/* =========================================================== PROGRAM ==== */
.program {
  position: relative;
  z-index: 1;
  flex: 1;
  display: flex;
  flex-direction: column;
  gap: var(--gap);
  width: 100%;
  max-width: var(--program-max-width);
  min-height: 0;
  margin: 0 auto;
}

.program-state {
  flex: 1;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 12px;
  padding: 40px 20px;
  text-align: center;
}

.program-state-text {
  margin: 0;
  font-size: 0.98em;
  color: var(--muted);
}

.program-retry {
  padding: 8px 16px;
  border: 1px solid rgba(3, 4, 94, 0.2);
  border-radius: 999px;
  background-color: #ffffff;
  color: var(--ink);
  font-family: inherit;
  font-size: 0.88em;
  font-weight: 650;
  cursor: pointer;
  transition: background-color 0.2s ease, border-color 0.2s ease;
}

.program-retry:hover {
  border-color: var(--accent);
  background-color: #f2f9fe;
}

.program-heading {
  padding: 0 clamp(2px, 0.4vw, 6px);
  animation: heading-in 0.8s var(--ease) both;
}

@keyframes heading-in {
  from {
    opacity: 0;
    transform: translate3d(0, 8px, 0);
  }
}

.program-conference {
  margin: 0;
  font-family: var(--font-display);
  font-size: clamp(2rem, 4.4vw, 3.8rem);
  font-weight: 400;
  line-height: 1.02;
  letter-spacing: 0.005em;
  color: var(--ink);
  text-wrap: balance;
  overflow-wrap: anywhere;
}

/* --------------------------------------------------------------- ROWS --- */
/* Rows grow with their content: no fixed heights, no clipped text. */
.card-row {
  display: grid;
  gap: var(--gap);
  align-items: stretch;
}

.card-row--three {
  grid-template-columns: repeat(3, minmax(0, 1fr));
}

.card-row--schedule-map {
  grid-template-columns: minmax(0, 0.85fr) minmax(0, 1.15fr);
}

.schedule-stack {
  display: flex;
  flex-direction: column;
  gap: var(--gap);
  min-width: 0;
}

/* -------------------------------------------------------------- PANELS --- */
/* White cards on the white page, hairline edges, one soft shadow. */
.panel {
  position: relative;
  display: flex;
  flex-direction: column;
  gap: clamp(12px, 1.2vw, 18px);
  min-width: 0;
  padding: clamp(16px, 1.5vw, 28px);
  border: 1px solid var(--line);
  border-radius: var(--radius);
  background:
    linear-gradient(180deg, rgba(255, 255, 255, 0.99), rgba(255, 255, 255, 0.92));
  box-shadow:
    0 1px 2px rgba(3, 4, 94, 0.04),
    0 24px 48px -38px rgba(3, 4, 94, 0.45);
  transition: border-color 0.35s ease, box-shadow 0.35s ease;
  animation: panel-in 0.8s var(--ease) both;
}

.panel:hover {
  border-color: rgba(3, 4, 94, 0.16);
  box-shadow:
    0 1px 2px rgba(3, 4, 94, 0.05),
    0 22px 44px -38px rgba(3, 4, 94, 0.35);
}

@keyframes panel-in {
  from {
    opacity: 0;
    transform: translate3d(0, 14px, 0);
  }
}

/* The top row lands first, then the schedule/map, then the remaining sections. */
.card-row--top .panel { animation-delay: 0.12s; }
.card-row--schedule-map .panel { animation-delay: 0.2s; }
.card-row--secondary .panel { animation-delay: 0.28s; }
.panel-restaurants { animation-delay: 0.34s; }

.panel-title {
  margin: 0;
  font-family: var(--font-display);
  font-size: clamp(1.1rem, 1.45vw, 1.35rem);
  font-weight: 700;
  line-height: 1.18;
  letter-spacing: 0.01em;
  color: var(--accent);
  overflow-wrap: anywhere;
}

/* Text parsed from the backend's * / ** markers. */
.rich :deep(strong),
.rich :deep(em) {
  color: var(--gold);
}

/* ---------------------------------------------------------------- PROSE --- */
/* `pre-wrap` keeps paragraphs and line breaks sent from the backend, while the cards
   themselves grow to whatever height the text needs. */
.prose {
  margin: 0;
  white-space: pre-wrap;
  overflow-wrap: anywhere;
  font-size: 0.98em;
  line-height: 1.68;
  color: var(--ink-2);
}

/* ------------------------------------------------------------- IMAGES --- */
/* Optional top/bottom images in any text panel. They sit inside the card's padding and
   keep their natural aspect ratio, so the box grows around whatever the admin supplies. */
.panel-image {
  display: block;
  width: 100%;
  height: auto;
  border: 1px solid var(--line);
  border-radius: 12px;
  background-color: #f7fafd;
}

/* ----------------------------------------------- MEMBER LISTS --- */
/* The same list layout is used for the Directors and the Special Thanks sections. */
.member-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
  margin: 0;
  padding: 0;
  list-style: none;
}

.member-row {
  display: flex;
  flex-direction: column;
  gap: 2px;
  padding: 10px 12px;
  border-radius: 11px;
  background-color: #f7fafd;
}

.member-name {
  font-size: 1em;
  font-weight: 650;
  line-height: 1.35;
  color: var(--ink);
}

.member-role {
  font-size: 0.82em;
  font-weight: 600;
  line-height: 1.4;
  letter-spacing: 0.08em;
  text-transform: uppercase;
  color: var(--muted);
}

/* ------------------------------------------------------------- SCHEDULE --- */
.panel-day {
  flex: 1;
}

.day-heading {
  display: flex;
  flex-wrap: wrap;
  align-items: baseline;
  justify-content: space-between;
  gap: 4px 12px;
}

.day-date {
  font-size: 0.86em;
  font-weight: 600;
  line-height: 1.4;
  color: var(--muted);
}

.schedule-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
  margin: 0;
  padding: 0;
  list-style: none;
}

.schedule-row {
  display: grid;
  grid-template-columns: minmax(3.4em, auto) minmax(0, 1fr);
  align-items: start;
  gap: 12px;
  padding: 10px 12px;
  border-radius: 11px;
  background-color: #f7fafd;
}

.schedule-time {
  padding-top: 1px;
  font-size: 0.8em;
  font-weight: 700;
  font-variant-numeric: tabular-nums;
  letter-spacing: 0.07em;
  color: var(--accent);
}

.schedule-body {
  display: flex;
  flex-direction: column;
  gap: 2px;
  min-width: 0;
}

.schedule-title {
  overflow-wrap: anywhere;
  font-size: 0.98em;
  font-weight: 600;
  line-height: 1.4;
  color: var(--ink);
}

.schedule-meta {
  overflow-wrap: anywhere;
  font-size: 0.86em;
  line-height: 1.4;
  color: var(--muted);
}

/* ----------------------------------------------------------------- MAPS --- */
.panel-map {
  flex: 1;
}

.map-heading {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 10px 16px;
}

/* The committee dropdown sits at the top right of the map card. */
.committee-picker {
  position: relative;
  display: inline-flex;
  min-width: 0;
  max-width: min(100%, 320px);
  margin-left: auto;
}

.committee-picker::after {
  content: '';
  position: absolute;
  top: 50%;
  right: 14px;
  width: 7px;
  height: 7px;
  border-right: 1.5px solid var(--muted);
  border-bottom: 1.5px solid var(--muted);
  transform: translateY(-70%) rotate(45deg);
  pointer-events: none;
}

.committee-select {
  width: 100%;
  padding: 8px 34px 8px 12px;
  border: 1px solid rgba(3, 4, 94, 0.16);
  border-radius: 10px;
  appearance: none;
  -webkit-appearance: none;
  background-color: #f7fafd;
  color: var(--ink);
  font-family: inherit;
  font-size: 0.9em;
  font-weight: 600;
  line-height: 1.3;
  text-overflow: ellipsis;
  cursor: pointer;
  transition: background-color 0.2s ease, border-color 0.2s ease;
}

.committee-select:hover {
  border-color: rgba(0, 157, 219, 0.4);
  background-color: #ffffff;
}

.committee-select:focus-visible {
  outline: 2px solid var(--accent);
  outline-offset: 2px;
}

.map-stage {
  display: flex;
  flex-direction: column;
  min-width: 0;
}

.committee-map-image {
  display: block;
  width: 100%;
  height: auto;
  border: 1px solid var(--line);
  border-radius: 14px;
  background-color: #f7fafd;
}

/* Full screen: the native Fullscreen API covers supporting browsers; the fixed overlay
   covers the rest (notably iOS) and paints above the whole page either way. */
.map-stage.is-expanded {
  position: fixed;
  inset: 0;
  z-index: 1000;
  align-items: center;
  justify-content: center;
  padding: clamp(12px, 3vw, 40px);
  background: rgba(0, 157, 219, 0.95);
}

.map-stage.is-expanded .committee-map-image {
  width: auto;
  max-width: 100%;
  height: auto;
  max-height: 100%;
  object-fit: contain;
  border: none;
  border-radius: 10px;
}

.map-close {
  position: absolute;
  top: calc(12px + env(safe-area-inset-top));
  right: calc(12px + env(safe-area-inset-right));
  display: inline-grid;
  place-items: center;
  width: 44px;
  height: 44px;
  padding: 0;
  border: 1px solid rgba(255, 255, 255, 0.4);
  border-radius: 999px;
  background: rgba(255, 255, 255, 0.16);
  color: #ffffff;
  cursor: pointer;
}

.map-close:hover,
.map-close:focus-visible {
  background: rgba(255, 255, 255, 0.28);
  outline: none;
}

.map-rotate-hint {
  position: absolute;
  left: 50%;
  bottom: calc(16px + env(safe-area-inset-bottom));
  transform: translateX(-50%);
  padding: 6px 12px;
  border-radius: 999px;
  background: rgba(255, 255, 255, 0.14);
  color: #ffffff;
  font-size: 0.76rem;
  white-space: nowrap;
}

@media (orientation: landscape), (min-width: 900px) {
  .map-rotate-hint {
    display: none;
  }
}

.map-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.link-arrow {
  flex: none;
  width: 0.82em;
  height: 0.82em;
}

.map-fullscreen-button {
  font-family: inherit;
  cursor: pointer;
}

.committee-map-link {
  align-self: flex-start;
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 8px 13px;
  border: 1px solid rgba(0, 157, 219, 0.4);
  border-radius: 10px;
  background-color: #ffffff;
  color: #0079ab;
  font-size: 0.86em;
  font-weight: 650;
  text-decoration: none;
  white-space: nowrap;
  transition: background-color 0.2s ease, border-color 0.2s ease;
}

.committee-map-link:hover {
  border-color: var(--accent);
  background-color: #eef7fd;
}

.map-placeholder {
  flex: 1;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 12px;
  min-height: clamp(360px, 42vw, 620px);
  padding: clamp(20px, 2.4vw, 36px);
  border: 1px dashed rgba(3, 4, 94, 0.16);
  border-radius: 14px;
  background-color: #f7fafd;
  /* A faint grid gives the placeholder the feel of a map before the real one is added. */
  background-image:
    linear-gradient(rgba(3, 4, 94, 0.045) 1px, transparent 1px),
    linear-gradient(90deg, rgba(3, 4, 94, 0.045) 1px, transparent 1px);
  background-size: 32px 32px, 32px 32px;
  color: var(--muted);
  text-align: center;
}

.map-placeholder svg {
  width: 36px;
  height: 36px;
  opacity: 0.7;
}

.map-placeholder strong {
  font-size: 0.95em;
  font-weight: 650;
  color: var(--ink);
}

.map-placeholder span {
  max-width: 52ch;
  font-size: 0.9em;
  line-height: 1.55;
}

/* -------------------------------------------------------------- RESTAURANTS */
.restaurant-list {
  display: flex;
  flex-direction: column;
  gap: clamp(5px, 0.8vh, 9px);
  margin: 0;
  padding: 0;
  list-style: none;
}

.restaurant-row {
  display: grid;
  grid-template-columns: minmax(0, 1fr) auto;
  align-items: start;
  gap: 6px 12px;
  padding: clamp(11px, 1.4vw, 16px);
  border-radius: 11px;
  background-color: #f7fafd;
}

/* The head is only a grouping wrapper; its children fill the row's grid cells so the
   description stops at the button's column instead of running underneath it. */
.restaurant-head {
  display: contents;
}

.restaurant-name {
  margin: 0;
  font-family: var(--font-display);
  font-size: clamp(1rem, 1.2vw, 1.15rem);
  font-weight: 700;
  line-height: 1.2;
  color: var(--ink);
  text-decoration: underline;
  text-underline-offset: 3px;
  overflow-wrap: anywhere;
}

.restaurant-link {
  flex: none;
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 5px 10px;
  border: 1px solid rgba(0, 157, 219, 0.4);
  border-radius: 999px;
  background-color: #ffffff;
  color: #0079ab;
  font-size: 0.82em;
  font-weight: 650;
  text-decoration: none;
  white-space: nowrap;
  transition: background-color 0.2s ease, border-color 0.2s ease;
}

.restaurant-link:hover {
  border-color: var(--accent);
  background-color: #eef7fd;
}

.restaurant-description {
  grid-column: 1;
  margin: 0;
  white-space: pre-wrap;
  overflow-wrap: anywhere;
  font-size: 0.95em;
  line-height: 1.65;
  color: var(--ink-2);
}

.restaurant-empty {
  margin: 0;
  font-size: 0.92em;
  color: var(--muted);
}

/* ======================================================== RESPONSIVE ==== */
/* Two columns: the third card in each text row spans the full width underneath. */
@media (max-width: 1160px) {
  .card-row--three {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }

  .card-row--three > :last-child:nth-child(odd) {
    grid-column: 1 / -1;
  }
}

/* The map needs room to read; once the schedule would be squeezed, stack the two. */
@media (max-width: 960px) {
  .card-row--schedule-map {
    grid-template-columns: minmax(0, 1fr);
  }

  .map-placeholder {
    min-height: clamp(320px, 54vw, 520px);
  }
}

/* The mobile quick-jump pill is hidden on wider screens. */
.jump-tabs {
  display: none;
}

/* One column on phones. */
@media (max-width: 760px) {
  .event-program-page {
    --gap: 12px;
    padding-bottom: calc(80px + env(safe-area-inset-bottom));
  }

  .jump-tabs {
    position: fixed;
    left: 50%;
    bottom: calc(14px + env(safe-area-inset-bottom));
    z-index: 60;
    display: flex;
    gap: 4px;
    max-width: calc(100vw - 24px);
    padding: 6px;
    border: 1px solid rgba(255, 255, 255, 0.55);
    border-radius: 999px;
    background-color: rgba(255, 255, 255, 0.78);
    box-shadow: 0 14px 34px -16px rgba(3, 4, 94, 0.45);
    -webkit-backdrop-filter: blur(14px);
    backdrop-filter: blur(14px);
    transform: translateX(-50%);
  }

  .jump-tab {
    flex: 1 1 auto;
    padding: 10px 12px;
    border: none;
    border-radius: 999px;
    background: transparent;
    color: var(--ink);
    font-family: inherit;
    font-size: 0.78rem;
    font-weight: 700;
    letter-spacing: 0.02em;
    white-space: nowrap;
    cursor: pointer;
  }

  .jump-tab:active,
  .jump-tab:focus-visible {
    background-color: rgba(0, 157, 219, 0.16);
    outline: none;
  }

  #committee-map,
  #timeline,
  #important-notes {
    scroll-margin-top: 14px;
  }

  /* A phone is too narrow for the name/description column beside the maps button, so
     the button drops under the name and the description takes the full width. */
  .restaurant-row {
    grid-template-columns: minmax(0, 1fr);
  }

  .restaurant-link {
    justify-self: start;
  }

  .restaurant-description {
    grid-column: auto;
  }

  .card-row--three {
    grid-template-columns: minmax(0, 1fr);
  }

  .card-row--three > :last-child:nth-child(odd) {
    grid-column: auto;
  }

  .map-placeholder {
    min-height: 320px;
  }

}

/* Motion is decoration here: keep the layout, drop the movement. */
@media (prefers-reduced-motion: reduce) {
  .program-heading,
  .panel {
    animation: none;
  }
}
</style>
