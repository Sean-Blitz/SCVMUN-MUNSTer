<template>
  <div class="advisor-page">
    <!-- TOP VIEW TABS: pills on desktop, a hamburger menu on phones. -->
    <AdvisorTabs />

    <!-- STATS SUMMARY -->
    <div class="stats-bar">
      <span>Total Delegates: <strong>{{ totalDelegates }}</strong></span>
      <span v-if="doubleDelegationCount" class="stats-note">
        Includes double-delegation committees (two delegates per sign-in).
      </span>
    </div>

    <!-- DELEGATE LIST CONTAINER -->
    <div class="list-container desktop-list">
      <!-- COLUMN HEADER LABELS -->
      <div class="table-headers">
        <span class="header-col">Assignment</span>
        <span class="header-col">Position Paper Status</span>
        <span class="header-col">Position Paper Grade</span>
        <span class="header-col">Delegate Hash</span>
        <span class="header-col">Registration Status</span>
        <span class="header-col">Waivers</span>
        <span class="header-col">Action</span>
      </div>

      <!-- DELEGATE ROWS / BOXES -->
      <div
        v-for="delegate in delegates"
        :key="delegate.id"
        class="delegate-box"
      >
        <!-- Assignment -->
        <div class="col-cell">
          <strong class="primary-text">{{ delegate.country }}</strong>
          <span class="sub-text">
            {{ delegate.committee }}
            <span v-if="delegate.doubleDelegation" class="double-chip" title="This sign-in represents two delegates">
              ×2
            </span>
          </span>
        </div>

        <!-- Position Paper Status -->
        <div class="col-cell">
          <span :class="['status-badge', getStatusClass(delegate.paperStatus)]">
            {{ delegate.paperStatus.toUpperCase() }}
          </span>
        </div>

        <!-- Position Paper Grade -->
        <div class="col-cell">
          <span class="grade-text">{{ delegate.paperGrade || 'N/A' }}</span>
        </div>

        <!-- Delegate Hash -->
        <div class="col-cell">
          <code class="hash-text">
            {{ hashesRevealed ? delegate.hash : '••••••••' }}
          </code>
        </div>

        <!-- Registration Status -->
        <div class="col-cell">
          <span :class="['reg-badge', delegate.registered ? 'reg-yes' : 'reg-no']">
            {{ delegate.registered ? 'Registered' : 'Pending' }}
          </span>
        </div>

        <!-- Waivers (mock until /advisor/delegates carries the field) -->
        <div class="col-cell">
          <span :class="['waiver-chip', waiverClass(delegate)]">
            {{ waiverLabel(delegate) }}
          </span>
        </div>

        <!-- Action / Download Button -->
        <div class="col-cell">
          <button
            class="btn-download"
            :disabled="delegate.paperStatus === 'unsubmitted'"
            @click="downloadPaper(delegate.id)"
          >
            Download PDF
          </button>
        </div>
      </div>
    </div>


    <!-- MOBILE DELEGATE LIST: one compact pill per delegate; the full record opens on click. -->
    <div class="list-container mobile-list">
      <button
        v-for="delegate in delegates"
        :key="delegate.id"
        type="button"
        class="delegate-row"
        :class="rowStatusClass(delegate)"
        @click="openDelegate(delegate)"
      >
        <span class="row-assignment">
          <strong class="row-country">{{ delegate.country || 'Unassigned' }}</strong>
          <span class="row-committee">{{ delegate.committee || 'No committee' }}</span>
        </span>
        <code class="row-hash">{{ hashesRevealed ? delegate.hash : '••••••••' }}</code>
      </button>
    </div>

    <!-- DELEGATE DETAILS: every field for the selected row, in a card over the page. -->
    <div
      v-if="selectedDelegate"
      class="modal-overlay detail-overlay"
      @click.self="closeDelegate"
    >
      <div
        class="detail-card"
        role="dialog"
        aria-modal="true"
        :aria-label="`${selectedDelegate.country || 'Delegate'} details`"
      >
        <button
          type="button"
          class="detail-close"
          aria-label="Close delegate details"
          @click="closeDelegate"
        >
          <svg viewBox="0 0 24 24" width="20" height="20" fill="none"
               stroke="currentColor" stroke-width="1.9" stroke-linecap="round"
               aria-hidden="true">
            <path d="m6 6 12 12M18 6 6 18" />
          </svg>
        </button>

        <header class="detail-head">
          <h3 class="detail-title">{{ selectedDelegate.country || 'Unassigned' }}</h3>
          <p class="detail-subtitle">
            {{ selectedDelegate.committee || 'No committee' }}
            <span
              v-if="selectedDelegate.doubleDelegation"
              class="double-chip"
              title="This sign-in represents two delegates"
            >×2</span>
          </p>
        </header>

        <dl class="detail-grid">
          <div class="detail-item">
            <dt>Position Paper Status</dt>
            <dd>
              <span :class="['status-badge', getStatusClass(selectedDelegate.paperStatus)]">
                {{ selectedDelegate.paperStatus.toUpperCase() }}
              </span>
            </dd>
          </div>
          <div class="detail-item">
            <dt>Position Paper Grade</dt>
            <dd class="grade-text">{{ selectedDelegate.paperGrade || 'N/A' }}</dd>
          </div>
          <div class="detail-item">
            <dt>Delegate Hash</dt>
            <dd>
              <code class="hash-text">
                {{ hashesRevealed ? selectedDelegate.hash : '••••••••' }}
              </code>
            </dd>
          </div>
          <div class="detail-item">
            <dt>Registration Status</dt>
            <dd>
              <span :class="['reg-badge', selectedDelegate.registered ? 'reg-yes' : 'reg-no']">
                {{ selectedDelegate.registered ? 'Registered' : 'Pending' }}
              </span>
            </dd>
          </div>
          <div class="detail-item">
            <dt>Waivers</dt>
            <dd>
              <span :class="['waiver-chip', waiverClass(selectedDelegate)]">
                {{ waiverLabel(selectedDelegate) }}
              </span>
            </dd>
          </div>
          <div class="detail-item">
            <dt>Paper Download</dt>
            <dd>
              <button
                class="btn-download"
                :disabled="selectedDelegate.paperStatus === 'unsubmitted'"
                @click="downloadPaper(selectedDelegate.id)"
              >
                Download PDF
              </button>
            </dd>
          </div>
        </dl>
      </div>
    </div>

    <!-- BOTTOM HASH REVEAL ACTION -->
    <div class="bottom-actions">
      <button
        v-if="!hashesRevealed"
        class="btn-reveal"
        @click="showPasswordModal = true"
      >
        Reveal All Hashes
      </button>
      <span v-else class="revealed-notice">
        ✓ Hashes are visible until you leave this page.
      </span>
    </div>

    <!-- PASSWORD VERIFICATION MODAL -->
    <div v-if="showPasswordModal" class="modal-overlay">
      <div class="modal-card">
        <h3>Confirm your password</h3>
        <p>Enter your password again to reveal the delegate hashes.</p>

        <p class="hash-disclaimer">
          <strong>Disclaimer:</strong> We strongly recommend that you do not share these hashes
          in bulk to your delegates, as anyone with it can register and impersonate the delegate.
          Please only send these logins to delegates privately, to avoid any issues.
        </p>

        <input
          type="password"
          v-model="passwordInput"
          placeholder="Advisor Password"
          @keyup.enter="verifyPasswordAndReveal"
        />

        <p v-if="errorMessage" class="error-msg">{{ errorMessage }}</p>

        <div class="modal-buttons">
          <button class="btn-confirm" @click="verifyPasswordAndReveal">Confirm</button>
          <button class="btn-cancel" @click="closeModal">Cancel</button>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import apiClient from '@/api/client'
import { ref, computed, onMounted, onBeforeUnmount } from 'vue'
import { useToastStore } from '@/stores/toast'
import AdvisorTabs from '@/components/AdvisorTabs.vue'

const toastStore = useToastStore()

// Reactive State
const totalDelegates = ref(0)
const delegates = ref([])
const hashesRevealed = ref(false)

// Rows are compact pills; the full record for the selected row opens in a card.
const selectedDelegateId = ref(null)
const selectedDelegate = computed(
  () => delegates.value.find((delegate) => delegate.id === selectedDelegateId.value) || null
)
const openDelegate = (delegate) => {
  selectedDelegateId.value = delegate.id
}
const closeDelegate = () => {
  selectedDelegateId.value = null
}

// Row tint follows the furthest progress the delegate has reached:
// unregistered (light red) -> registered but no paper (gold) -> submitted (light blue)
// -> graded (light green). Text stays black in every state.
const rowStatusClass = (delegate) => {
  if (!delegate.registered) return 'row-unregistered'
  if (delegate.paperStatus === 'graded') return 'row-graded'
  if (delegate.paperStatus === 'submitted') return 'row-submitted'
  return 'row-unsubmitted'
}

// `total` already counts people (a double-delegation row is two), so this only decides
// whether the explanatory note is shown and which rows carry the ×2 chip.
const doubleDelegationCount = computed(
  () => delegates.value.filter((delegate) => delegate.doubleDelegation).length
)

// Modal State
const showPasswordModal = ref(false)
const passwordInput = ref('')
const errorMessage = ref('')

// `GET /advisor/delegates` carries `waivers: {signed, total}`; the fallback keeps an older
// payload from breaking the column.
const waiversOf = (delegate) => delegate.waivers || { signed: 0, total: 0 }

const waiverLabel = (delegate) => {
  const { signed, total } = waiversOf(delegate)
  if (!total) return 'No waivers'
  return `${signed}/${total} signed`
}

const waiverClass = (delegate) => {
  const { signed, total } = waiversOf(delegate)
  if (!total) return ''
  if (signed === total) return 'is-complete'
  if (signed > 0) return 'is-partial'
  return ''
}

// Map paper status to badge colors
const getStatusClass = (status) => {
  switch (status) {
    case 'submitted':
      return 'status-submitted'
    case 'graded':
      return 'status-graded'
    case 'unsubmitted':
    default:
      return 'status-unsubmitted'
  }
}

// 1. Refactored Paper Download Handler
const downloadPaper = async (delegateId) => {
  try {
    const response = await apiClient.get(`/advisor/delegates/${delegateId}/paper`, {
      responseType: 'blob' // Required for PDF/file download
    })

    const blob = new Blob([response.data], { type: 'application/pdf' })
    const url = window.URL.createObjectURL(blob)
    const link = document.createElement('a')
    link.href = url
    link.setAttribute('download', `delegate_${delegateId}_paper.pdf`)
    document.body.appendChild(link)
    link.click()
    link.remove()
    window.URL.revokeObjectURL(url)
  } catch (err) {
    toastStore.showToast('The position paper could not be downloaded.', 'error')
  }
}

// 2. Refactored Password Verification & Hash Unlocking
const verifyPasswordAndReveal = async () => {
  if (!passwordInput.value) {
    errorMessage.value = 'Password is required.'
    return
  }

  try {
    // Send password to unlock decrypted delegate hashes
    const response = await apiClient.post('/advisor/verify-hashes', {
      password: passwordInput.value
    })

    // Update delegates list with returned unmasked hashes
    delegates.value = response.data.delegates
    hashesRevealed.value = true
    toastStore.showToast('The delegate hashes are now visible.', 'success')
    closeModal()
  } catch (err) {
    errorMessage.value = err.response?.data?.message || 'The password you entered is incorrect.'
  }
}

const closeModal = () => {
  showPasswordModal.value = false
  passwordInput.value = ''
  errorMessage.value = ''
}

const handleKeydown = (event) => {
  if (event.key === 'Escape' && selectedDelegateId.value != null) closeDelegate()
}

onMounted(() => window.addEventListener('keydown', handleKeydown))
onBeforeUnmount(() => window.removeEventListener('keydown', handleKeydown))

// 3. Refactored Initial Data Fetch on Mount
onMounted(async () => {
  try {
    const response = await apiClient.get('/advisor/delegates')
    delegates.value = response.data.delegates
    totalDelegates.value = response.data.total
  } catch (err) {
    // Global toast interceptor handles network/server errors automatically
  }
})
</script>

<style scoped>
/* ============================================================ PAGE ====== */
/* The same white surface, navy ink and hairline rules as the login and delegate
   pages, so every role's portal reads as one product. Nothing here touches the
   data: only colour, spacing, radius and shadow are set. */
.advisor-page {
  --ink: #03045e;
  --ink-2: #232d5c;
  --muted: #63708c;
  --line: rgba(3, 4, 94, 0.09);
  --accent: #009ddb;
  --green: #15803d;
  --red: #b42318;
  --gap: clamp(12px, 1.6vh, 18px);
  --radius: 16px;
  --ease: cubic-bezier(0.22, 1, 0.36, 1);
  --font: var(--font-theme);

  box-sizing: border-box;
  display: flex;
  flex-direction: column;
  gap: var(--gap);
  width: 100%;
  max-width: 1240px;
  margin: 0 auto;
  padding: clamp(14px, 2.1vh, 24px) clamp(16px, 2.4vw, 34px);
  color: var(--muted);
  font-family: var(--font);
  font-size: clamp(0.95rem, 1.75vh, 1.08rem);
  line-height: 1.5;
  letter-spacing: 0.005em;
  -webkit-font-smoothing: antialiased;
  -moz-osx-font-smoothing: grayscale;
  background: #ffffff;
}

/* =========================================================== TOGGLE ===== */
/* Segmented pills: the page in view carries the navy weight, the other stays a
   quiet outline, exactly like the primary/secondary pairing on the login page. */
.toggle-container {
  display: flex;
  flex-wrap: wrap;
  justify-content: center;
  gap: 10px;
}

.toggle-btn {
  min-width: 210px;
  padding: 10px 22px;
  border: 1px solid var(--line);
  border-radius: 999px;
  background-color: #ffffff;
  color: var(--muted);
  font-family: inherit;
  font-size: 0.85em;
  font-weight: 700;
  letter-spacing: 0.12em;
  text-transform: uppercase;
  cursor: pointer;
  transition:
    background-color 0.25s ease,
    border-color 0.25s ease,
    color 0.25s ease,
    transform 0.25s var(--ease);
}

.toggle-btn:hover:not(.active) {
  border-color: rgba(3, 4, 94, 0.18);
  color: var(--ink);
  transform: translateY(-1px);
}

.toggle-btn.active {
  border-color: var(--ink);
  background-color: var(--ink);
  color: #ffffff;
}

/* ============================================================= STATS ===== */
.stats-bar {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 11px 16px;
  border: 1px solid var(--line);
  border-left: 3px solid var(--ink);
  border-radius: 14px;
  background-color: #ffffff;
  box-shadow: 0 1px 2px rgba(3, 4, 94, 0.04);
  font-size: 0.84em;
  font-weight: 700;
  letter-spacing: 0.12em;
  text-transform: uppercase;
  color: var(--muted);
}

.stats-bar strong {
  color: var(--ink);
  font-size: 1.35em;
  letter-spacing: 0;
  font-variant-numeric: tabular-nums;
}

/* The bar itself is uppercase micro-copy; the explanation reads as a sentence instead. */
.stats-bar .stats-note {
  font-size: 0.86em;
  font-weight: 600;
  letter-spacing: 0.02em;
  text-transform: none;
  color: var(--muted);
}

/* ============================================================== LIST ===== */
.list-container {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.table-headers {
  display: grid;
  grid-template-columns: 1.5fr 1.2fr 1fr 1fr 1fr 1fr 1.2fr;
  gap: 10px;
  padding: 0 18px;
}

.header-col {
  font-size: 0.74em;
  font-weight: 700;
  letter-spacing: 0.14em;
  text-transform: uppercase;
  color: var(--muted);
}

/* ROWS: white cards on white, separated by a hairline and one soft shadow. */
.delegate-box {
  display: grid;
  grid-template-columns: 1.5fr 1.2fr 1fr 1fr 1fr 1fr 1.2fr;
  align-items: center;
  gap: 10px;
  padding: 14px 18px;
  border: 1px solid var(--line);
  border-radius: 14px;
  background: linear-gradient(180deg, rgba(255, 255, 255, 0.99), rgba(255, 255, 255, 0.92));
  box-shadow:
    0 1px 2px rgba(3, 4, 94, 0.04),
    0 20px 40px -38px rgba(3, 4, 94, 0.45);
  transition:
    border-color 0.3s ease,
    box-shadow 0.3s ease,
    transform 0.3s var(--ease);
  animation: row-in 0.7s var(--ease) both;
}

.delegate-box:hover {
  border-color: rgba(3, 4, 94, 0.16);
  transform: translateY(-1px);
  box-shadow:
    0 1px 2px rgba(3, 4, 94, 0.05),
    0 22px 44px -38px rgba(3, 4, 94, 0.35);
}

@keyframes row-in {
  from {
    opacity: 0;
    transform: translate3d(0, 10px, 0);
  }
}

.col-cell {
  display: flex;
  flex-direction: column;
  justify-content: center;
  min-width: 0;
}

.primary-text {
  overflow: hidden;
  text-overflow: ellipsis;
  color: var(--ink);
  font-size: 1em;
  font-weight: 650;
}

.sub-text {
  overflow: hidden;
  text-overflow: ellipsis;
  color: var(--muted);
  font-size: 0.9em;
}

/* Marks the rows whose committee gives each sign-in to two delegates. */
.double-chip {
  display: inline-block;
  margin-left: 6px;
  padding: 1px 6px;
  border-radius: 999px;
  background-color: #e0f2fe;
  color: #0369a1;
  font-size: 0.8em;
  font-weight: 700;
  letter-spacing: 0.04em;
  vertical-align: middle;
}

.grade-text {
  color: var(--ink);
  font-size: 0.98em;
  font-weight: 650;
  font-variant-numeric: tabular-nums;
}

.hash-text {
  width: fit-content;
  max-width: 100%;
  overflow: hidden;
  text-overflow: ellipsis;
  padding: 4px 9px;
  border: 1px solid var(--line);
  border-radius: 8px;
  background-color: #f7fafd;
  color: var(--ink-2);
  font-family: 'SFMono-Regular', ui-monospace, Menlo, Consolas, monospace;
  font-size: 0.86em;
  letter-spacing: 0.04em;
}

/* ============================================================ BADGES ===== */
.status-badge {
  display: inline-flex;
  align-items: center;
  width: fit-content;
  padding: 4px 10px;
  border-radius: 999px;
  font-size: 0.82em;
  font-weight: 700;
  letter-spacing: 0.09em;
  text-transform: uppercase;
  white-space: nowrap;
}

/* Nothing submitted yet is the resting state, not a problem: plain ink on a hairline. */
.status-unsubmitted {
  border: 1px solid var(--line);
  background-color: transparent;
  color: var(--muted);
}

.status-submitted {
  border: 1px solid rgba(3, 4, 94, 0.1);
  background-color: #f2f4f8;
  color: var(--ink-2);
}

.status-graded {
  background-color: rgba(22, 163, 74, 0.1);
  color: var(--green);
}

.reg-badge {
  font-size: 0.84em;
  font-weight: 700;
  letter-spacing: 0.1em;
  text-transform: uppercase;
}

.reg-yes {
  color: var(--green);
}

.reg-no {
  color: var(--muted);
}

/* =========================================================== BUTTONS ===== */
.btn-download {
  padding: 7px 13px;
  border: 1px solid rgba(0, 157, 219, 0.4);
  border-radius: 9px;
  background-color: #ffffff;
  color: #0079ab;
  font-family: inherit;
  font-size: 0.82em;
  font-weight: 650;
  cursor: pointer;
  transition:
    background-color 0.25s ease,
    border-color 0.25s ease,
    transform 0.25s var(--ease),
    box-shadow 0.25s ease;
}

.btn-download:hover:not(:disabled) {
  border-color: var(--accent);
  background-color: #f2f9fe;
  transform: translateY(-1px);
  box-shadow: 0 10px 20px -16px rgba(0, 121, 171, 0.9);
}

.btn-download:disabled {
  border-color: rgba(3, 4, 94, 0.12);
  color: #9aa5b1;
  cursor: not-allowed;
}

.bottom-actions {
  display: flex;
  justify-content: center;
  margin-top: 6px;
}

.btn-reveal {
  padding: 11px 22px;
  border: 0;
  border-radius: 999px;
  background-color: var(--ink);
  color: #ffffff;
  font-family: inherit;
  font-size: 0.82em;
  font-weight: 700;
  letter-spacing: 0.12em;
  text-transform: uppercase;
  cursor: pointer;
  box-shadow: 0 12px 24px -18px rgba(3, 4, 94, 0.9);
  transition:
    background-color 0.25s ease,
    transform 0.25s var(--ease),
    box-shadow 0.25s ease;
}

.btn-reveal:hover {
  background-color: #071f7a;
  transform: translateY(-1px);
  box-shadow: 0 16px 28px -18px rgba(3, 4, 94, 0.9);
}

.btn-reveal:active {
  transform: translateY(0) scale(0.99);
}

.revealed-notice {
  display: inline-flex;
  align-items: center;
  padding: 7px 15px;
  border-radius: 999px;
  background-color: rgba(22, 163, 74, 0.1);
  color: var(--green);
  font-size: 0.82em;
  font-weight: 700;
  letter-spacing: 0.08em;
  text-transform: uppercase;
}

/* ============================================================= MODAL ===== */
.modal-overlay {
  position: fixed;
  inset: 0;
  z-index: 100;
  display: flex;
  justify-content: center;
  align-items: center;
  padding: 20px;
  background-color: rgba(3, 4, 94, 0.45);
  backdrop-filter: blur(2px);
}

.modal-card {
  box-sizing: border-box;
  display: flex;
  flex-direction: column;
  gap: 16px;
  width: 100%;
  max-width: 400px;
  padding: 28px;
  border: 1px solid var(--line);
  border-radius: 18px;
  background-color: #ffffff;
  box-shadow: 0 40px 80px -40px rgba(3, 4, 94, 0.6);
  animation: modal-in 0.45s var(--ease) both;
}

@keyframes modal-in {
  from {
    opacity: 0;
    transform: translate3d(0, 12px, 0) scale(0.98);
  }
}

.modal-card h3 {
  margin: 0;
  font-size: 1.06em;
  font-weight: 650;
  letter-spacing: -0.005em;
  color: var(--ink);
}

.modal-card p {
  margin: 0;
  font-size: 0.96em;
  line-height: 1.55;
  color: var(--muted);
}

.hash-disclaimer {
  padding: 10px 12px;
  border-left: 2px solid var(--gold);
  background-color: #fbfdff;
}

/* Underline field, the same treatment the login inputs use. */
.modal-card input {
  width: 100%;
  box-sizing: border-box;
  padding: 10px 2px;
  border: none;
  border-bottom: 1px solid var(--line);
  border-radius: 0;
  background: transparent;
  color: var(--ink);
  font-family: inherit;
  font-size: 1em;
  letter-spacing: 0.01em;
  transition: border-color 0.2s ease;
}

.modal-card input:focus {
  outline: none;
  border-bottom-color: #023e8a;
}

.modal-card input::placeholder {
  color: rgba(3, 4, 94, 0.45);
}

.error-msg {
  color: var(--red) !important;
  font-size: 0.9em !important;
}

.modal-buttons {
  display: flex;
  gap: 10px;
  margin-top: 4px;
}

.btn-confirm {
  flex: 1;
  padding: 11px;
  border: 0;
  border-radius: 10px;
  background-color: var(--ink);
  color: #ffffff;
  font-family: inherit;
  font-size: 0.84em;
  font-weight: 700;
  letter-spacing: 0.1em;
  text-transform: uppercase;
  cursor: pointer;
  transition:
    background-color 0.25s ease,
    transform 0.25s var(--ease);
}

.btn-confirm:hover {
  background-color: #071f7a;
  transform: translateY(-1px);
}

.btn-cancel {
  flex: 1;
  padding: 11px;
  border: 1px solid var(--line);
  border-radius: 10px;
  background-color: #ffffff;
  color: var(--ink-2);
  font-family: inherit;
  font-size: 0.84em;
  font-weight: 700;
  letter-spacing: 0.1em;
  text-transform: uppercase;
  cursor: pointer;
  transition:
    border-color 0.25s ease,
    color 0.25s ease;
}

.btn-cancel:hover {
  border-color: rgba(3, 4, 94, 0.2);
  color: var(--ink);
}

.waiver-chip {
  padding: 4px 10px;
  border-radius: 999px;
  font-size: 0.72rem;
  font-weight: 700;
  letter-spacing: 0.04em;
  white-space: nowrap;
  background-color: #f1f4f9;
  color: var(--muted);
}

.waiver-chip.is-complete {
  background-color: #e7f6ec;
  color: #136635;
}

.waiver-chip.is-partial {
  background-color: #fff4e5;
  color: #8a4b00;
}

/* The compact pill list is the phone view; desktop keeps the wide table. */
.mobile-list {
  display: none;
}

/* ======================================================= DELEGATE ROWS ===== */
.delegate-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 14px;
  width: 100%;
  box-sizing: border-box;
  padding: 13px 20px;
  border: 1px solid rgba(3, 4, 94, 0.1);
  border-radius: 999px;
  /* Each status tint is light and translucent; the text is always black. */
  background-color: transparent;
  color: #000000;
  font-family: inherit;
  text-align: left;
  cursor: pointer;
  transition:
    transform 0.25s var(--ease),
    box-shadow 0.25s ease,
    border-color 0.25s ease;
  animation: row-in 0.7s var(--ease) both;
}

.delegate-row:hover {
  border-color: rgba(3, 4, 94, 0.2);
  transform: translateY(-1px);
  box-shadow: 0 12px 26px -22px rgba(3, 4, 94, 0.55);
}

.delegate-row.row-unregistered {
  background-color: rgba(239, 68, 68, 0.1);
}

.delegate-row.row-unsubmitted {
  background-color: rgba(232, 198, 4, 0.18);
}

.delegate-row.row-submitted {
  background-color: rgba(0, 157, 219, 0.12);
}

.delegate-row.row-graded {
  background-color: rgba(22, 163, 74, 0.12);
}

.delegate-row .row-assignment,
.delegate-row .row-country,
.delegate-row .row-committee,
.delegate-row .row-hash {
  color: #000000;
}

.row-assignment {
  display: flex;
  flex-direction: column;
  gap: 1px;
  min-width: 0;
}

.row-country,
.row-committee {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.row-country {
  font-size: 0.98em;
  font-weight: 700;
}

.row-committee {
  font-size: 0.8em;
}

.row-hash {
  flex: none;
  max-width: 45vw;
  overflow: hidden;
  text-overflow: ellipsis;
  padding: 5px 11px;
  border: 1px solid rgba(0, 0, 0, 0.16);
  border-radius: 999px;
  background-color: rgba(255, 255, 255, 0.4);
  font-family: 'SFMono-Regular', ui-monospace, Menlo, Consolas, monospace;
  font-size: 0.78em;
  letter-spacing: 0.04em;
  white-space: nowrap;
}

/* ==================================================== DELEGATE DETAIL CARD === */
.detail-overlay {
  z-index: 120;
  padding: clamp(12px, 3vw, 32px);
}

.detail-card {
  position: relative;
  box-sizing: border-box;
  width: min(100%, 760px);
  max-height: min(88dvh, 900px);
  overflow-y: auto;
  padding: clamp(20px, 3vw, 32px);
  border: 1px solid var(--line);
  border-radius: 22px;
  background-color: #ffffff;
  box-shadow: 0 40px 90px -40px rgba(3, 4, 94, 0.65);
  animation: modal-in 0.45s var(--ease) both;
}

.detail-close {
  position: absolute;
  top: 14px;
  right: 14px;
  display: inline-grid;
  place-items: center;
  width: 40px;
  height: 40px;
  padding: 0;
  border: 1px solid var(--line);
  border-radius: 999px;
  background-color: #ffffff;
  color: var(--ink);
  cursor: pointer;
}

.detail-close:hover,
.detail-close:focus-visible {
  border-color: rgba(0, 157, 219, 0.4);
  background-color: #f2f9fe;
  outline: none;
}

.detail-head {
  padding-right: 48px;
}

.detail-title {
  margin: 0;
  font-size: clamp(1.4rem, 2.6vw, 2rem);
  font-weight: 700;
  line-height: 1.15;
  color: var(--ink);
  overflow-wrap: anywhere;
}

.detail-subtitle {
  margin: 4px 0 0;
  font-size: 0.95em;
  color: var(--muted);
}

.detail-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(min(220px, 100%), 1fr));
  gap: 12px;
  margin: 20px 0 0;
}

.detail-item {
  display: flex;
  flex-direction: column;
  gap: 6px;
  padding: 12px 14px;
  border-radius: 12px;
  background-color: #f7fafd;
}

.detail-item dt {
  font-size: 0.7em;
  font-weight: 700;
  letter-spacing: 0.1em;
  text-transform: uppercase;
  color: var(--muted);
}

.detail-item dd {
  margin: 0;
  min-width: 0;
}

/* ========================================================== RESPONSIVE === */
@media (max-width: 900px) {
  .desktop-list {
    display: none;
  }

  .mobile-list {
    display: flex;
  }

  .toggle-btn {
    flex: 1;
    min-width: 0;
  }
}

@media (max-width: 600px) {
  .detail-card {
    width: 100%;
    max-height: 92dvh;
    border-radius: 18px;
  }

  .delegate-row {
    padding: 12px 16px;
  }
}

@media (prefers-reduced-motion: reduce) {
  .delegate-box,
  .delegate-row,
  .detail-card,
  .modal-card {
    animation: none;
  }
}
</style>
