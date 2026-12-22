<template>
  <div class="delegate-page">
    <!-- PLATFORM: the shared header every role dashboard carries. -->
    <PlatformBar />

    <!-- DASHBOARD: the whole brief on one screen - no scrolling, no scroll-driven motion -->
    <main class="dashboard">
      <!-- THREE COLUMNS: identity + links on the left, announcements over the submission form
           in the middle, and the chair's verdict running the full height on the right. -->
      <div class="board">
        <div class="column">
          <!-- DELEGATE INFO PANEL -->
          <section class="panel panel-delegate">
            <h2 class="panel-title">Delegate Information</h2>
            <div class="info-content">
              <div class="info-row">
                <span class="info-label">Committee</span>
                <span class="info-value">{{ dashboardData.delegate.committee || 'Unassigned' }}</span>
              </div>
              <!-- The topic sits under the committee it describes, unlabelled: it reads as
                   part of the committee line rather than as another field. -->
              <p v-if="dashboardData.delegate.committeeTopic" class="committee-topic">
                {{ dashboardData.delegate.committeeTopic }}
              </p>
              <div class="info-row">
                <span class="info-label">Chairs</span>
                <span class="info-value">{{ chairNames }}</span>
              </div>
              <div class="info-row">
                <span class="info-label">Country Assignment</span>
                <span class="info-value">{{ dashboardData.delegate.country || 'Unassigned' }}</span>
              </div>
            </div>
          </section>

          <!-- CONFERENCE / GENERAL INFO PANEL -->
          <section class="panel panel-links">
            <h2 class="panel-title">Conference &amp; General Info</h2>
            <div class="links-container">
              <div
                v-for="(link, index) in formattedLinks"
                :key="index"
                class="link-box"
              >
                <a
                  v-if="safeHref(link.url) && link.text"
                  :href="safeHref(link.url)"
                  target="_blank"
                  rel="noopener noreferrer"
                >
                  <span class="link-name">{{ link.text }}</span>
                  <span class="link-url">{{ link.url }}</span>
                </a>
              </div>
            </div>
          </section>
        </div>

        <!-- MIDDLE COLUMN: announcements on top, the submission form beneath them -->
        <div class="column">
          <section
            v-if="dashboardData.announcements.length"
            class="panel announcement-card"
          >
            <h2 class="panel-title">
              {{ dashboardData.announcements.length > 1 ? 'Announcements' : 'Announcement' }}
            </h2>
            <div class="announcement-lines">
              <p
                v-for="(announcement, index) in dashboardData.announcements"
                :key="index"
                class="announcement-line"
              >
                {{ announcement }}
              </p>
            </div>
          </section>

          <!-- SUBMISSION PANEL -->
          <section class="panel panel-paper">
            <h2 class="panel-title">Pre-Conference Submissions</h2>

            <!-- INSTRUCTIONS LIST -->
            <div v-if="positionPaper.instructions.length" class="instructions-block">
              <ol class="instructions-list">
                <li
                  v-for="(instruction, index) in positionPaper.instructions"
                  :key="index"
                >
                  {{ instruction }}
                </li>
              </ol>
            </div>

            <!-- STATUS DISPLAY -->
            <div class="status-block">
              <span :class="['status-badge', statusClass]">
                {{ positionPaper.status.toUpperCase() }}
              </span>
              <router-link :to="{ name: 'delegate-waivers' }" class="btn-waivers">
                Open waivers
              </router-link>
            </div>

            <!-- OWN PAPER DOWNLOAD, once something has been submitted -->
            <div v-if="positionPaper.status !== 'unsubmitted'" class="paper-download-block">
              <button class="btn-download-paper" :disabled="downloadingPaper" @click="downloadMyPaper">
                <span class="btn-icon" aria-hidden="true">
                  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round">
                    <path d="M12 4v10" />
                    <path d="m8 10 4 4 4-4" />
                    <path d="M5 19h14" />
                  </svg>
                </span>
                <span>{{ downloadingPaper ? 'Preparing…' : 'Download my position paper' }}</span>
              </button>
              <span class="download-hint">This is a PDF copy of the file you submitted.</span>
            </div>

            <!-- FILE UPLOAD BOX -->
            <form @submit.prevent="submitPaper" class="upload-box">
              <label for="pdf-upload" class="upload-label">Select or Drag PDF Document</label>
              <input
                id="pdf-upload"
                type="file"
                accept="application/pdf"
                @change="handleFileSelect"
                class="file-input"
              />
              <button
                type="submit"
                class="btn-submit"
                :disabled="!selectedFile"
              >
                Upload Position Paper
              </button>
            </form>
          </section>
        </div>

        <!-- GRADE & FEEDBACK PANEL -->
        <section class="panel panel-grade">
          <h2 class="panel-title">Grade &amp; Chair Feedback</h2>

          <!-- AWAITING GRADING -->
          <div v-if="!isGraded" class="grade-empty">
            <span class="grade-empty-icon" aria-hidden="true">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round">
                <circle cx="12" cy="12" r="9" />
                <path d="M12 7.5V12l3 1.8" />
              </svg>
            </span>
            <p v-if="positionPaper.status === 'submitted'">
              Your chair can read the paper now. The score and any comments will appear here
              once it has been graded.
            </p>
            <p v-else>
              Upload a PDF of your position paper to get a grade and written feedback from your
              chair.
            </p>
          </div>

          <!-- GRADED -->
          <template v-else>
            <div class="grade-summary">
              <div class="grade-total">
                <span class="grade-total-label">Final Score</span>
                <strong class="grade-total-value">{{ scoreDisplay }}</strong>
              </div>
              <span :class="['status-badge', statusClass]">
                {{ positionPaper.status.toUpperCase() }}
              </span>
            </div>

            <div v-if="criteria.length" class="rubric-breakdown">
              <h3 class="subsection-title">Rubric Breakdown</h3>
              <div
                v-for="criterion in criteria"
                :key="criterion.id"
                class="criterion-row"
              >
                <div class="criterion-head">
                  <span class="criterion-label">{{ criterion.label }}</span>
                  <span class="criterion-score">{{ criterion.score }} / {{ criterion.maxScore }}</span>
                </div>
                <div class="criterion-bar-bg">
                  <div
                    class="criterion-bar-fill"
                    :class="{ low: criterionPercent(criterion) < 50 }"
                    :style="{ width: criterionPercent(criterion) + '%' }"
                  ></div>
                </div>
              </div>
            </div>
            <p v-else class="grade-muted">
              No per-criterion breakdown was recorded for this paper.
            </p>

            <div class="feedback-block">
              <h3 class="subsection-title">Chair Comments</h3>
              <p class="feedback-text">{{ feedback || 'The chair did not leave any comments.' }}</p>
            </div>
          </template>
        </section>
      </div>
    </main>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import apiClient from '@/api/client'
import { useToastStore } from '@/stores/toast'
import PlatformBar from '@/components/PlatformBar.vue'
import { safeHref } from '@/utils/url'

const toastStore = useToastStore()

// Local state for dashboard data
const dashboardData = ref({
  announcements: [],
  delegate: {
    committee: '',
    country: '',
    committeeTopic: '',
    chairs: []
  },
  conferenceLinks: [],
  positionPaper: {
    status: 'unsubmitted', // 'unsubmitted', 'submitted', 'graded'
    score: '',
    feedback: '',
    instructions: [],
    criteria: []
  }
})

const selectedFile = ref(null)
const downloadingPaper = ref(false)

// Shorthand for the position paper panel state
const positionPaper = computed(() => dashboardData.value.positionPaper)

const chairNames = computed(() => {
  const chairs = dashboardData.value.delegate.chairs || []
  return chairs.length ? chairs.join(', ') : 'Undecided'
})

// Pad or trim links array to strictly 5 slot boxes
const formattedLinks = computed(() => {
  const links = [...(dashboardData.value.conferenceLinks || [])]
  while (links.length < 5) {
    links.push({ text: '', url: '' })
  }
  return links.slice(0, 5)
})

// Dynamic class for status indicators
const statusClass = computed(() => {
  switch (dashboardData.value.positionPaper.status) {
    case 'submitted':
      return 'status-submitted'
    case 'graded':
      return 'status-graded'
    case 'unsubmitted':
    default:
      return 'status-unsubmitted'
  }
})

/* --- Chair grade & feedback --- */

// The grade panel only shows results once a chair has graded the paper
const isGraded = computed(() => positionPaper.value.status === 'graded')

// Per-criterion marks, already joined with their labels and maxima by the backend
const criteria = computed(() => positionPaper.value.criteria || [])

const scoreDisplay = computed(() => {
  const raw = positionPaper.value.score
  return raw === '' || raw === null || raw === undefined ? '—' : raw
})
const feedback = computed(() => positionPaper.value.feedback || '')

// Percentage of the maximum for a single rubric criterion (guards against maxScore 0)
const criterionPercent = (criterion) => {
  const max = Number(criterion.maxScore)
  if (!max) return 0
  return Math.min(100, Number(((Number(criterion.score) / max) * 100).toFixed(1)))
}

// File selection handler
const handleFileSelect = (event) => {
  const file = event.target.files[0]
  if (file && file.type === 'application/pdf') {
    selectedFile.value = file
  } else {
    selectedFile.value = null
  }
}

// Upload submission function
const submitPaper = async () => {
  if (!selectedFile.value) return

  const formData = new FormData()
  formData.append('paper', selectedFile.value)

  try {
    // No explicit Content-Type: the browser has to add the multipart boundary, and
    // setting the header by hand would send "multipart/form-data" without one.
    await apiClient.post('/delegate/upload-paper', formData)

    // Reflect the new status locally so the panel updates immediately
    dashboardData.value.positionPaper.status = 'submitted'
    selectedFile.value = null
    toastStore.showToast('Your position paper has been submitted.', 'success')
  } catch (error) {
    // Backend errors are surfaced globally by the client.js toast interceptor
  }
}

// Download the delegate's own submitted paper. Fetched as a blob because a plain link
// would not carry the Authorization header.
const downloadMyPaper = async () => {
  downloadingPaper.value = true
  try {
    const response = await apiClient.get('/delegate/my-paper', { responseType: 'blob' })

    const blob = new Blob([response.data], { type: 'application/pdf' })
    const url = window.URL.createObjectURL(blob)
    const link = document.createElement('a')
    link.href = url
    link.setAttribute(
      'download',
      `${dashboardData.value.delegate.country || 'My'}_Position_Paper.pdf`
    )
    document.body.appendChild(link)
    link.click()
    link.remove()
    window.URL.revokeObjectURL(url)
  } catch (error) {
    // A 404 (nothing submitted, or the stored file is gone) surfaces via the toast interceptor
  } finally {
    downloadingPaper.value = false
  }
}

// Fetch dashboard data from backend on mount
onMounted(async () => {
  try {
    const response = await apiClient.get('/delegate/my-assignment')
    const data = response.data || {}

    // Merge defensively so a partial payload still renders (and never throws in template)
    dashboardData.value = {
      announcements: data.announcements || [],
      delegate: {
        committee: data.delegate?.committee || '',
        country: data.delegate?.country || '',
        committeeTopic: data.delegate?.committeeTopic || '',
        chairs: data.delegate?.chairs || []
      },
      conferenceLinks: data.conferenceLinks || [],
      positionPaper: {
        status: data.positionPaper?.status || 'unsubmitted',
        score: data.positionPaper?.score ?? '',
        feedback: data.positionPaper?.feedback || '',
        instructions: data.positionPaper?.instructions || [],
        criteria: data.positionPaper?.criteria || []
      }
    }
  } catch (error) {
    // Backend errors are surfaced globally by the client.js toast interceptor
  }
})
</script>

<style scoped>
/* ============================================================ PAGE ====== */
/* One screen, no scroll: the header, the announcements and the three cards are laid out
   to fill the viewport, with every type size tied to the page's own font size so the
   whole composition tightens together on shorter screens instead of overflowing. */
.delegate-page {
  --shell-pad: 20px; /* matches AppLayout's main padding, which the page cancels out */
  --ink: #03045e;
  --ink-2: #232d5c;
  --muted: #63708c;
  --line: rgba(3, 4, 94, 0.09);
  --accent: #009ddb;
  --gold: #e8c604;
  --green: #16a34a;
  --gap: clamp(10px, 1.5vh, 16px);
  --radius: 18px;
  --ease: cubic-bezier(0.22, 1, 0.36, 1);
  --font: var(--font-theme);

  position: relative;
  isolation: isolate;
  box-sizing: border-box;
  display: flex;
  flex-direction: column;
  gap: var(--gap);
  min-height: 100svh;
  margin: calc(-1 * var(--shell-pad));
  padding: clamp(14px, 2.1vh, 24px) clamp(16px, 2.4vw, 34px) clamp(12px, 1.8vh, 20px);
  color: var(--muted);
  font-family: var(--font);
  font-size: clamp(0.95rem, 1.75vh, 1.08rem);
  line-height: 1.5;
  letter-spacing: 0.005em;
  -webkit-font-smoothing: antialiased;
  -moz-osx-font-smoothing: grayscale;
  /* PLAIN WHITE: the page matches the rest of the app's white surfaces. The cards carry
     their own hairline borders and shadows, so separation does not need a tinted wash. */
  background: #ffffff;
}

/* ========================================================= DASHBOARD ==== */
.dashboard {
  position: relative;
  z-index: 1;
  flex: 1;
  display: flex;
  flex-direction: column;
  gap: var(--gap);
  width: 100%;
  max-width: 1240px;
  min-height: 0;
  margin: 0 auto;
}

/* Three columns give each panel a full-height row, so the whole brief fits without the
   page ever needing a scrollbar. */
.board {
  flex: 1;
  display: grid;
  grid-template-columns: minmax(0, 0.95fr) minmax(0, 1.08fr) minmax(0, 1fr);
  gap: var(--gap);
  min-height: 0;
}

.column {
  display: flex;
  flex-direction: column;
  gap: var(--gap);
  min-width: 0;
  min-height: 0;
}

/* ANNOUNCEMENTS
   The first block of the board's middle column, not a banner floating over it: Delegate
   Information sits to its left, Grade & Chair Feedback runs the full height on its right, and
   the submission form is directly beneath it. The warm fill and gold edge are what keep it
   reading as a notice rather than as one more white card. */
.announcement-card {
  flex: none;
  gap: clamp(7px, 1vh, 11px);
  border-left: 3px solid var(--gold);
  background:
    linear-gradient(180deg, rgba(255, 253, 242, 0.98), rgba(255, 253, 242, 0.9));
  animation-delay: 0.1s;
}

.announcement-lines {
  display: flex;
  flex-direction: column;
  gap: 6px;
  min-width: 0;
}

/* Plain lines inside the one card: a separator instead of a border per announcement. */
.announcement-line {
  margin: 0;
  font-size: 1em;
  line-height: 1.5;
  color: var(--ink);
}

.announcement-line + .announcement-line {
  padding-top: 7px;
  border-top: 1px dashed rgba(3, 4, 94, 0.14);
}

/* PANELS: white cards on the tinted page, hairline edges, one soft shadow. */
.panel {
  position: relative;
  display: flex;
  flex-direction: column;
  gap: clamp(9px, 1.3vh, 14px);
  min-width: 0;
  padding: clamp(13px, 1.9vh, 20px) clamp(14px, 1.5vw, 22px);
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

/* The cards land in reading order: identity, links, the paper, then the verdict. */
.panel-delegate { animation-delay: 0.16s; }
.panel-links { animation-delay: 0.24s; }
.panel-paper { animation-delay: 0.3s; }
.panel-grade { animation-delay: 0.38s; }

.panel-links {
  flex: 1;
}

.panel-title {
  display: flex;
  align-items: center;
  gap: 8px;
  margin: 0;
  font-size: 1.04em;
  font-weight: 650;
  line-height: 1.25;
  letter-spacing: -0.005em;
  color: var(--ink);
}

/* CONFERENCE LINKS: five quiet wells that fill the card's spare height. */
.links-container {
  flex: 1;
  display: flex;
  flex-direction: column;
  gap: clamp(5px, 0.8vh, 9px);
  min-height: 0;
}

.link-box {
  flex: 1;
  display: flex;
  align-items: center;
  min-height: clamp(28px, 3.4vh, 38px);
  padding: 0 11px;
  border: 1px solid transparent;
  border-radius: 11px;
  background-color: #f7fafd;
  transition:
    background-color 0.25s ease,
    border-color 0.25s ease,
    transform 0.3s var(--ease);
}

.link-box:hover {
  border-color: rgba(0, 157, 219, 0.24);
  background-color: #ffffff;
  transform: translateX(2px);
}

.link-box a {
  display: flex;
  flex-direction: column;
  gap: 1px;
  width: 100%;
  min-width: 0;
  text-decoration: none;
}

.link-name {
  overflow: hidden;
  white-space: nowrap;
  text-overflow: ellipsis;
  /* Sized up from 0.84em: this is the panel's actual content, not a caption. */
  font-size: 1em;
  font-weight: 600;
  letter-spacing: 0.005em;
  color: var(--ink);
}

.link-url {
  overflow: hidden;
  white-space: nowrap;
  text-overflow: ellipsis;
  font-size: 0.92em;
  color: var(--muted);
}

.link-box a:hover .link-name {
  color: #0079ab;
}

/* DELEGATE INFO */
.info-content {
  display: flex;
  flex-direction: column;
  gap: clamp(6px, 0.9vh, 9px);
}

.info-row {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 12px;
  padding: clamp(7px, 1vh, 10px) 12px;
  border-radius: 11px;
  background-color: #f7fafd;
}

/* The committee's topic: no label of its own, indented to sit under the committee row and
   read as a continuation of it. */
.committee-topic {
  margin: 0;
  padding: 0 12px 2px 15px;
  border-left: 2px solid rgba(3, 4, 94, 0.12);
  /* Sized with the values around it rather than as small print: it is the one line that says
     what the committee is actually debating. */
  font-size: 1em;
  line-height: 1.5;
  color: var(--ink-2);
}

.info-label {
  flex: none;
  font-size: 0.8em;
  font-weight: 600;
  letter-spacing: 0.1em;
  text-transform: uppercase;
  color: var(--muted);
}

.info-value {
  overflow: hidden;
  text-overflow: ellipsis;
  font-size: 0.98em;
  font-weight: 600;
  text-align: right;
  color: var(--ink);
}

/* POSITION PAPER PANEL */
.panel-paper {
  gap: clamp(9px, 1.3vh, 13px);
  /* Grows into the space left under the announcements, so the middle column ends level with
     the other two instead of stopping short of the bottom. */
  flex: 1;
}

.instructions-block {
  padding: clamp(8px, 1.1vh, 12px) 12px;
  border-radius: 12px;
  background-color: #f7fafd;
}

.instructions-list {
  margin: 0;
  padding-left: 1.15em;
  font-size: 0.9em;
  line-height: 1.5;
  color: var(--ink-2);
}

.instructions-list li + li {
  margin-top: 3px;
}

.instructions-list li::marker {
  font-weight: 600;
  color: var(--accent);
}

.status-block {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  padding: 7px 12px;
  border-radius: 11px;
  background-color: #f7fafd;
}

.status-label {
  font-size: 0.8em;
  font-weight: 600;
  letter-spacing: 0.1em;
  text-transform: uppercase;
  color: var(--muted);
}

.status-badge {
  display: inline-flex;
  align-items: center;
  padding: 4px 10px;
  border-radius: 999px;
  font-size: 0.8em;
  font-weight: 700;
  letter-spacing: 0.09em;
  white-space: nowrap;
}

/* Nothing submitted yet is the resting state, not a problem: plain ink on a hairline. */
.status-unsubmitted {
  border: 1px solid var(--line);
  background-color: transparent;
  color: var(--muted);
}

.status-submitted {
  background-color: #f2f4f8;
  color: var(--ink-2);
}

.status-graded {
  background-color: #f2f4f8;
  color: var(--ink);
}

/* GRADE & FEEDBACK PANEL */
.panel-grade {
  flex: 1;
  gap: clamp(9px, 1.3vh, 14px);
}

.grade-empty {
  flex: 1;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 10px;
  padding: clamp(16px, 2.4vh, 26px) 16px;
  border: 1px dashed rgba(3, 4, 94, 0.14);
  border-radius: 14px;
  background-color: #f7fafd;
  text-align: center;
}

.grade-empty p {
  margin: 0;
  max-width: 30ch;
  font-size: 0.9em;
  line-height: 1.5;
}

.grade-empty-icon {
  display: grid;
  place-items: center;
  width: 34px;
  height: 34px;
  border-radius: 50%;
  background-color: #ffffff;
  color: var(--muted);
  border: 1px solid var(--line);
}

.grade-empty-icon svg {
  width: 18px;
  height: 18px;
}

.grade-summary {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  padding: clamp(10px, 1.4vh, 14px) 14px;
  border-radius: 12px;
  background-color: #f7fafd;
}

.grade-total {
  display: flex;
  flex-direction: column;
  gap: 1px;
}

.grade-total-label {
  font-size: 0.78em;
  font-weight: 600;
  letter-spacing: 0.12em;
  text-transform: uppercase;
  color: var(--muted);
}

.grade-total-value {
  font-size: 1.55em;
  font-weight: 700;
  line-height: 1.1;
  letter-spacing: -0.02em;
  font-variant-numeric: tabular-nums;
  color: var(--green);
}

.rubric-breakdown {
  display: flex;
  flex-direction: column;
  gap: clamp(7px, 1vh, 11px);
}

.subsection-title {
  margin: 0;
  font-size: 0.78em;
  font-weight: 700;
  letter-spacing: 0.12em;
  text-transform: uppercase;
  color: var(--muted);
}

.criterion-row {
  display: flex;
  flex-direction: column;
  gap: 5px;
}

.criterion-head {
  display: flex;
  justify-content: space-between;
  gap: 10px;
  font-size: 0.92em;
}

.criterion-label {
  color: var(--ink-2);
}

.criterion-score {
  font-weight: 600;
  font-variant-numeric: tabular-nums;
  white-space: nowrap;
  color: var(--ink);
}

.criterion-bar-bg {
  height: 6px;
  overflow: hidden;
  border-radius: 999px;
  background-color: rgba(3, 4, 94, 0.08);
}

.criterion-bar-fill {
  height: 100%;
  border-radius: inherit;
  background-color: var(--ink);
  transform-origin: left center;
  animation: bar-grow 1.15s var(--ease) 0.5s both;
}

.criterion-bar-fill.low {
  background-color: var(--muted);
}

/* Each bar follows the one above it, so the rubric fills in like a report being read. */
.criterion-row:nth-child(2) .criterion-bar-fill { animation-delay: 0.58s; }
.criterion-row:nth-child(3) .criterion-bar-fill { animation-delay: 0.66s; }
.criterion-row:nth-child(4) .criterion-bar-fill { animation-delay: 0.74s; }
.criterion-row:nth-child(5) .criterion-bar-fill { animation-delay: 0.82s; }
.criterion-row:nth-child(6) .criterion-bar-fill { animation-delay: 0.9s; }

@keyframes bar-grow {
  from { transform: scaleX(0); }
}

.grade-muted {
  margin: 0;
  font-size: 0.9em;
  font-style: italic;
  color: #6b7c8d;
}

.feedback-block {
  flex: 1;
  display: flex;
  flex-direction: column;
  gap: 7px;
  min-height: 0;
}

.feedback-text {
  flex: 1;
  margin: 0;
  padding: 11px 13px;
  border: 1px solid rgba(3, 4, 94, 0.07);
  border-radius: 12px;
  background-color: #f7fafd;
  font-size: 0.95em;
  line-height: 1.55;
  color: var(--ink-2);
  white-space: pre-wrap;
}

/* FILE UPLOAD: pinned to the foot of the card, so the form sits level across columns. */
.upload-box {
  display: flex;
  flex-direction: column;
  gap: 9px;
  margin-top: auto;
  padding: clamp(9px, 1.2vh, 13px);
  border: 1px dashed rgba(3, 4, 94, 0.16);
  border-radius: 13px;
  background-color: #f9fbfd;
}

.upload-label {
  font-size: 0.8em;
  font-weight: 700;
  letter-spacing: 0.12em;
  text-transform: uppercase;
  color: var(--muted);
}

.file-input {
  max-width: 100%;
  font-family: inherit;
  font-size: 0.85em;
  color: var(--muted);
}

.file-input::file-selector-button {
  margin-right: 10px;
  padding: 6px 10px;
  border: 1px solid rgba(3, 4, 94, 0.14);
  border-radius: 8px;
  background-color: #ffffff;
  color: var(--ink);
  font-family: inherit;
  font-size: 1em;
  font-weight: 600;
  cursor: pointer;
  transition: background-color 0.2s ease, border-color 0.2s ease;
}

.file-input::file-selector-button:hover {
  border-color: rgba(0, 157, 219, 0.4);
  background-color: #eef6fc;
}

.paper-download-block {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
}

.btn-download-paper {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  padding: 7px 13px;
  border: 1px solid rgba(0, 157, 219, 0.4);
  border-radius: 9px;
  background-color: #ffffff;
  color: #0079ab;
  font-family: inherit;
  font-size: 0.86em;
  font-weight: 650;
  cursor: pointer;
  transition:
    background-color 0.25s ease,
    border-color 0.25s ease,
    transform 0.25s var(--ease),
    box-shadow 0.25s ease;
}

.btn-icon {
  display: inline-flex;
}

.btn-icon svg {
  width: 13px;
  height: 13px;
}

.btn-download-paper:hover:not(:disabled) {
  border-color: var(--accent);
  background-color: #f2f9fe;
  transform: translateY(-1px);
  box-shadow: 0 10px 20px -16px rgba(0, 121, 171, 0.9);
}

.btn-download-paper:disabled {
  border-color: rgba(3, 4, 94, 0.12);
  color: #9aa5b1;
  cursor: not-allowed;
}

.download-hint {
  font-size: 0.84em;
  color: var(--muted);
}

.btn-submit {
  align-self: flex-start;
  padding: 9px 18px;
  border: 0;
  border-radius: 10px;
  background-color: var(--ink);
  color: #ffffff;
  font-family: inherit;
  font-size: 0.88em;
  font-weight: 650;
  letter-spacing: 0.01em;
  cursor: pointer;
  transition:
    background-color 0.25s ease,
    transform 0.25s var(--ease),
    box-shadow 0.25s ease;
}

.btn-submit:hover:not(:disabled) {
  background-color: #071f7a;
  transform: translateY(-1px);
  box-shadow: 0 12px 24px -16px rgba(3, 4, 94, 0.9);
}

.btn-submit:active:not(:disabled) {
  transform: translateY(0) scale(0.99);
}

.btn-submit:disabled {
  background-color: #eef2f6;
  color: #9aa5b1;
  cursor: not-allowed;
}

/* ======================================================== RESPONSIVE ==== */
/* Two columns: identity and links keep the left rail, the paper and the grade stack. */
@media (max-width: 1000px) {
  .board {
    grid-template-columns: minmax(0, 1fr) minmax(0, 1fr);
  }

  .column {
    grid-row: span 2;
  }
}

@media (max-width: 768px) {
  .delegate-page {
    --shell-pad: 12px; /* matches AppLayout's phone padding */
    --gap: 10px;
    padding: 12px 12px 20px;
  }

  .board {
    grid-template-columns: minmax(0, 1fr);
  }

  .column {
    grid-row: auto;
  }
}

/* Motion is decoration here: keep the layout, drop the movement. */
@media (prefers-reduced-motion: reduce) {
  .announcement-card,
  .panel,
  .criterion-bar-fill,
  .grade-empty-icon {
    animation: none;
  }

  .link-box,
  .btn-download-paper,
  .btn-submit {
    transition: none;
  }
}

.status-block {
  flex-wrap: wrap;
}

.btn-waivers {
  flex: none;
  padding: 10px 17px;
  border: 1px solid #071f7a;
  border-radius: 10px;
  background-color: #071f7a;
  color: #ffffff;
  font-size: 0.9em;
  font-weight: 700;
  text-decoration: none;
  white-space: nowrap;
  box-shadow: 0 8px 18px -12px rgba(7, 31, 122, 0.9);
  transition:
    background-color 0.2s ease,
    border-color 0.2s ease,
    transform 0.2s ease;
}

.btn-waivers:hover {
  border-color: #166534;
  background-color: #15803d;
  transform: translateY(-1px);
}
</style>
