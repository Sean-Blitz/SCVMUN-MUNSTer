<template>
  <div :class="['waivers-page', `role-${role}`]">
    <!-- ROLE NAVIGATION: advisors keep the same three-way switch as their other pages. -->
    <div v-if="role === 'advisor'" class="toggle-container">
      <button class="toggle-btn" @click="router.push({ name: 'advisor-delegates' })">
        Delegates Overview
      </button>
      <button class="toggle-btn" @click="router.push({ name: 'school-overview' })">
        School Overview
      </button>
      <button class="toggle-btn active" @click="router.push({ name: 'advisor-waivers' })">
        Waivers
      </button>
    </div>
    <div v-else class="toggle-container">
      <button class="toggle-btn" @click="router.push({ name: 'delegate-dashboard' })">
        Back to dashboard
      </button>
    </div>

    <header class="page-header">
      <h1>Waivers</h1>
      <p class="page-sub">
        Replacing our messy paper forms from the previous years is this new waiver system. <br> Signing a waiver here is <b>still legally binding!</b>
        <br>
        Please note due dates and try to have it done long before the conference begins.
      </p>
    </header>

    <!-- LIST -->
    <div v-if="mode === 'list'" class="waiver-list">
      <div v-if="loading" class="empty-state">Loading your waivers…</div>
      <div v-else-if="!waivers.length" class="empty-state">
        No waivers are assigned to you right now.
      </div>

      <button
        v-for="waiver in waivers"
        v-else
        :key="waiver.id"
        class="waiver-card"
        :class="[`is-${waiver.status}`, { 'is-overdue': waiver.overdue }]"
        @click="openWaiver(waiver)"
      >
        <div class="card-main">
          <span class="card-title">{{ waiver.title }}</span>
          <span class="card-desc">{{ waiver.description }}</span>
          <span class="card-meta">
            {{ waiver.questionCount }} question{{ waiver.questionCount === 1 ? '' : 's' }}
            <template v-if="waiver.dueAt"> · <strong class="due-date">due {{ formatDate(waiver.dueAt) }}</strong></template>
          </span>
        </div>
        <div class="card-side">
          <span :class="['status-chip', waiver.status]">
            {{ waiver.status === 'signed' ? 'Signed' : 'Pending' }}
          </span>
          <span v-if="waiver.overdue && waiver.status !== 'signed'" class="overdue-chip">Overdue</span>
          <span v-if="waiver.amendedAt" class="amended-note">Amended {{ formatDate(waiver.amendedAt) }}</span>
        </div>
      </button>
    </div>

    <!-- ONE FORM -->
    <section v-else-if="form" class="waiver-panel">
      <button class="btn-back" @click="backToList">← All waivers</button>

      <h2 class="panel-title">{{ form.title }}</h2>
      <p class="panel-desc">{{ mode === 'view' ? signedDescription : form.description }}</p>

      <div class="due-row">
        <span v-if="form.dueAt" class="due-pill" :class="{ 'is-overdue': overdue }">
          Due {{ formatDate(form.dueAt) }}{{ overdue ? ' · overdue' : '' }}
        </span>
        <span v-else class="due-pill is-none">No deadline</span>
        <span class="version-pill">Version {{ mode === 'view' && signature ? signature.formVersion : form.version }}</span>
      </div>

      <!-- FILL / AMEND -->
      <template v-if="mode === 'fill' || mode === 'amend'">
        <div v-if="errors.length" ref="errorSummary" class="error-summary" role="alert">
          <strong>Check these before signing:</strong>
          <ul>
            <li v-for="error in errors" :key="error">{{ error }}</li>
          </ul>
        </div>

        <div v-if="mode === 'amend'" class="amend-note">
          You are resubmitting. The previous answers are kept for the record; the newest
          submission is what the Secretariat sees.
        </div>
        <div v-else-if="formChangedSinceSigning" class="amend-note">
          The form has changed since you signed it. This resubmission will use version
          {{ form.version }}.
        </div>

        <WaiverFields v-model="answers" :questions="form.questions" />

        <!-- The statement the signature is agreeing to, immediately above the signature. -->
        <div v-if="form.agreement" class="agreement-block">
          <p class="agreement-text">{{ form.agreement }}</p>
        </div>

        <div class="signature-block">
          <div v-for="slot in form.signatures" :key="slot.id" class="signature-row">
            <label :for="`waiver-signature-${slot.id}`" class="field-label signature-label">
              {{ slot.label }}
            </label>
            <input
              :id="`waiver-signature-${slot.id}`"
              v-model="signatureNames[slot.id]"
              type="text"
              class="field-input"
              maxlength="120"
              autocomplete="name"
              placeholder="Full name"
            />
          </div>
          <span class="signature-hint">
            Your name, the time and the form version are recorded with your answers.
          </span>
        </div>

        <div class="panel-actions">
          <button class="btn-primary" :disabled="saving" @click="submit">
            {{ saving ? 'Signing…' : mode === 'amend' ? 'Resubmit waiver' : 'Sign waiver' }}
          </button>
          <button v-if="signature" class="btn-secondary" :disabled="saving" @click="mode = 'view'">
            View signed copy
          </button>
          <button class="btn-secondary" :disabled="saving" @click="backToList">Cancel</button>
        </div>
      </template>

      <!-- READ-ONLY COPY OF WHAT WAS SIGNED -->
      <template v-else-if="mode === 'view'">
        <div class="signed-banner">
          <strong>Signed {{ formatDate(signature.signedAt) }}</strong>
          <span v-if="signature.amendedAt"> · last amended {{ formatDate(signature.amendedAt) }}</span>
          <span> · v{{ signature.formVersion }}</span>
        </div>

        <div class="signature-block signed-signatures">
          <div v-for="slot in signedSignatures" :key="slot.id" class="signature-row">
            <span class="field-label signature-label">{{ slot.label }}</span>
            <span class="signed-signature-name">{{ slot.name }}</span>
          </div>
        </div>

        <div v-if="signedAgreement" class="agreement-block">
          <p class="agreement-text">{{ signedAgreement }}</p>
        </div>

        <WaiverFields
          :questions="signedQuestions"
          :model-value="signature.answers"
          readonly
          id-prefix="signed"
        />

        <div class="panel-actions">
          <button class="btn-primary" @click="startAmend">Edit this waiver</button>
          <button class="btn-secondary" @click="backToList">Close</button>
        </div>
      </template>
    </section>
  </div>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import apiClient from '@/api/client'
import { useAuthStore } from '@/stores/auth'
import { useToastStore } from '@/stores/toast'
import WaiverFields from './WaiverFields.vue'

// The server's own error text ("Answer required: …") is more useful than axios's.
const apiMessage = (error, fallback) => error?.response?.data?.message || fallback

const router = useRouter()
const authStore = useAuthStore()
const toastStore = useToastStore()

const role = computed(() => authStore.user?.role || 'delegate')

const waivers = ref([])
const loading = ref(false)

const mode = ref('list') // 'list' | 'fill' | 'view' | 'amend'
const form = ref(null)
const signature = ref(null)
const answers = ref({})
const signatureNames = ref({})
const saving = ref(false)
const errors = ref([])
const errorSummary = ref(null)

const overdue = computed(() => {
  if (!form.value?.dueAt) return false
  const now = new Date()
  const today = `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, '0')}-${String(now.getDate()).padStart(2, '0')}`
  return form.value.dueAt < today
})

// The version they signed, not the current one: an admin's later edit must not make the
// read-only view show text this person never agreed to.
const signedVersion = computed(() =>
  (form.value?.versions || []).find((version) => version.version === signature.value?.formVersion)
)

const signedQuestions = computed(
  () => signedVersion.value?.questions || form.value?.questions || []
)

const signedDescription = computed(
  () => signedVersion.value?.description || form.value?.description || ''
)

const signedAgreement = computed(
  () => signedVersion.value?.agreement || form.value?.agreement || ''
)

const signedSignatures = computed(() => {
  const stored = signature.value?.signatures || []
  if (stored.length) return stored
  return [{ id: 'signature', label: 'Signature', name: signature.value?.signatureName || '' }]
})

const formChangedSinceSigning = computed(
  () => signature.value && form.value && signature.value.formVersion !== form.value.version
)

function formatDate(value) {
  if (!value) return ''
  const date = new Date(value.length === 10 ? `${value}T00:00:00` : value)
  if (Number.isNaN(date.getTime())) return value
  return date.toLocaleDateString(undefined, { day: 'numeric', month: 'short', year: 'numeric' })
}

async function load() {
  loading.value = true
  try {
    waivers.value = (await apiClient.get('/waivers')).data
  } catch (error) {
    toastStore.showToast(apiMessage(error, 'Could not load your waivers.'), 'error')
  } finally {
    loading.value = false
  }
}

async function openWaiver(waiver) {
  errors.value = []
  try {
    form.value = (await apiClient.get(`/waivers/${waiver.id}`)).data
    if (waiver.status === 'signed') {
      // Read-only first; startAmend() is what loads the answers into the form.
      signature.value = (await apiClient.get(`/waivers/${waiver.id}/signature`)).data
      mode.value = 'view'
    } else {
      answers.value = {}
      signatureNames.value = {}
      mode.value = 'fill'
    }
  } catch (error) {
    toastStore.showToast(apiMessage(error, 'Could not open that waiver.'), 'error')
  }
}

function startAmend() {
  answers.value = { ...(signature.value?.answers || {}) }
  signatureNames.value = Object.fromEntries(
    (signature.value?.signatures || []).map((slot) => [slot.id, slot.name])
  )
  if (!Object.keys(signatureNames.value).length && form.value?.signatures?.length) {
    signatureNames.value = { [form.value.signatures[0].id]: signature.value?.signatureName || '' }
  }
  errors.value = []
  mode.value = 'amend'
}

function backToList() {
  mode.value = 'list'
  form.value = null
  signature.value = null
  errors.value = []
  load()
}

function validate() {
  const missing = form.value.questions
    .filter((question) => question.required && !String(answers.value[question.id] || '').trim())
    .map((question) => question.label)
  const found = []
  const missingSignatures = (form.value.signatures || [])
    .filter((slot) => !String(signatureNames.value[slot.id] || '').trim())
    .map((slot) => slot.label)
  if (missingSignatures.length) found.push(`Signature required: ${missingSignatures.join(', ')}.`)
  if (missing.length) found.push(`Answer: ${missing.join(', ')}.`)
  errors.value = found
  if (found.length) {
    // The summary sits above the fields; scroll to it so a red outline further down a phone
    // screen is not the only signal.
    requestAnimationFrame(() => errorSummary.value?.scrollIntoView({ block: 'center' }))
    return false
  }
  return true
}

async function submit() {
  if (!validate()) return
  saving.value = true
  try {
    const result = (
      await apiClient.post(`/waivers/${form.value.id}/sign`, {
        signatureName: String(signatureNames.value[form.value.signatures[0]?.id] || '').trim(),
        signatures: Object.fromEntries(
          (form.value.signatures || []).map((slot) => [
            slot.id,
            String(signatureNames.value[slot.id] || '').trim()
          ])
        ),
        answers: { ...answers.value }
      })
    ).data
    toastStore.showToast(
      result.resubmitted ? 'Your waiver has been resubmitted.' : 'Your waiver has been signed.',
      'success'
    )
    backToList()
  } catch (error) {
    toastStore.showToast(apiMessage(error, 'Could not save your waiver.'), 'error')
  } finally {
    saving.value = false
  }
}

onMounted(load)
</script>

<style scoped>
.waivers-page {
  /* Waiver copy was inheriting the navy body ink; the forms read as black text, while the
     green signed/approved states keep their own colour. */
  --ink: #000;
  --muted: #333;
  max-width: 820px;
  margin: 0 auto;
  padding: clamp(16px, 3vw, 32px);
}

/* Advisors reach this page from the same tab strip as their other two views, so it keeps
   that page's width, padding and button treatment rather than shrinking into its own card. */
.waivers-page.role-advisor {
  max-width: 1240px;
  padding: clamp(14px, 2.1vh, 24px) clamp(16px, 2.4vw, 34px);
}

/* The tab strip uses the page width above; the waiver content keeps its readable column. */
.waivers-page.role-advisor .page-header,
.waivers-page.role-advisor .waiver-list,
.waivers-page.role-advisor .waiver-panel {
  max-width: 820px;
  margin-left: auto;
  margin-right: auto;
}

.toggle-container {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin-bottom: 22px;
}

.toggle-btn {
  padding: 10px 16px;
  border: 1px solid var(--line, #d8dee8);
  border-radius: 999px;
  background-color: #fff;
  font-size: 0.85rem;
  font-weight: 600;
  color: var(--ink);
  cursor: pointer;
}

.toggle-btn.active {
  border-color: rgb(48 88 190 / 45%);
  background-color: rgb(48 88 190 / 8%);
  color: #1e3a8a;
}

/* Match the Delegates Overview / School Overview tabs exactly. */
.waivers-page.role-advisor .toggle-container {
  justify-content: center;
  gap: 10px;
}

.waivers-page.role-advisor .toggle-btn {
  min-width: 210px;
  padding: 10px 22px;
  border-color: rgba(3, 4, 94, 0.12);
  color: #63708c;
  font-size: 0.85em;
  font-weight: 700;
  letter-spacing: 0.12em;
  text-transform: uppercase;
}

.waivers-page.role-advisor .toggle-btn.active {
  border-color: #03045e;
  background-color: #03045e;
  color: #ffffff;
}

.page-header h1 {
  margin: 0 0 6px;
  font-size: clamp(1.35rem, 3.6vw, 1.8rem);
  color: var(--ink);
}

.page-sub {
  margin: 0 0 22px;
  font-size: 0.9rem;
  line-height: 1.5;
  color: var(--muted);
}

.waiver-list {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.waiver-card {
  box-sizing: border-box;
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 16px;
  width: 100%;
  padding: 18px;
  border: 1px solid var(--line, #d8dee8);
  border-radius: 14px;
  background-color: #fff;
  text-align: left;
  font-family: inherit;
  cursor: pointer;
  transition: border-color 0.2s ease, box-shadow 0.2s ease;
}

.waiver-card:hover {
  border-color: rgb(48 88 190 / 40%);
  box-shadow: 0 10px 24px -18px rgb(3 4 94 / 45%);
}

.waiver-card.is-overdue {
  border-left: 3px solid #b42318;
}

.card-main {
  display: flex;
  flex-direction: column;
  gap: 5px;
  min-width: 0;
}

.card-title {
  font-size: 1rem;
  font-weight: 650;
  color: var(--ink);
}

.card-desc {
  font-size: 0.84rem;
  line-height: 1.45;
  color: var(--muted);
}

.card-meta {
  font-size: 0.76rem;
  color: var(--muted);
}

.card-side {
  display: flex;
  flex-direction: column;
  align-items: flex-end;
  gap: 6px;
  flex: none;
}

.status-chip,
.overdue-chip,
.due-pill,
.version-pill {
  padding: 4px 10px;
  border-radius: 999px;
  font-size: 0.7rem;
  font-weight: 700;
  letter-spacing: 0.06em;
  text-transform: uppercase;
}

.status-chip.pending {
  background-color: #fff4e5;
  color: #8a4b00;
}

.status-chip.signed {
  background-color: #e7f6ec;
  color: #136635;
}

.overdue-chip {
  background-color: #fdecea;
  color: #b42318;
}

.amended-note {
  font-size: 0.7rem;
  color: var(--muted);
}

.waiver-panel {
  padding: 20px;
  border: 1px solid var(--line, #d8dee8);
  border-radius: 16px;
  background-color: #fff;
  overflow-wrap: anywhere;
}

.btn-back {
  padding: 6px 0;
  border: none;
  background: none;
  font-family: inherit;
  font-size: 0.85rem;
  font-weight: 600;
  color: #1e3a8a;
  cursor: pointer;
}

.panel-title {
  margin: 6px 0 6px;
  font-size: 1.2rem;
  color: var(--ink);
}

.panel-desc {
  margin: 0 0 14px;
  font-size: 0.88rem;
  line-height: 1.5;
  color: var(--muted);
}

.due-row {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin-bottom: 20px;
}

.due-pill,
.version-pill {
  background-color: #f3f6fb;
  color: var(--muted);
}

.due-date {
  color: #b42318;
  font-weight: 650;
}

.due-pill {
  background-color: #fdecea;
  color: #b42318;
}

.due-pill.is-none {
  background-color: #f3f6fb;
  color: var(--muted);
}

.due-pill.is-overdue {
  background-color: #b42318;
  color: #ffffff;
}

.error-summary {
  margin-bottom: 18px;
  padding: 14px 16px;
  border: 1px solid rgb(180 35 24 / 30%);
  border-radius: 12px;
  background-color: #fdecea;
  font-size: 0.86rem;
  color: #7a1c12;
}

.error-summary ul {
  margin: 6px 0 0;
  padding-left: 18px;
}

.amend-note {
  margin-bottom: 16px;
  padding: 12px 14px;
  border-radius: 10px;
  background-color: #f3f6fb;
  font-size: 0.82rem;
  line-height: 1.45;
  color: #1e3a8a;
}

.agreement-block {
  margin: 24px 0 20px;
  padding: 16px 18px;
  border: 1px solid var(--line, #d8dee8);
  border-radius: 12px;
  background-color: #f8fafc;
}

.agreement-text {
  margin: 0;
  font-size: 0.86rem;
  line-height: 1.55;
  color: var(--ink);
  white-space: pre-wrap;
}

.signature-block {
  display: flex;
  flex-direction: column;
  gap: 12px;
  margin-top: 24px;
}

/* Each label sits to the left of its signature line; phones stack them. */
.signature-row {
  display: flex;
  align-items: center;
  gap: 14px;
}

.signature-label {
  flex: 0 0 30%;
  min-width: 0;
}

.signed-signature-name {
  flex: 1;
  min-width: 0;
  padding: 8px 0;
  border-bottom: 1px solid var(--line, #d8dee8);
  font-weight: 600;
}

@media (max-width: 640px) {
  .signature-row {
    flex-direction: column;
    align-items: stretch;
    gap: 6px;
  }

  .signature-label {
    flex-basis: auto;
  }
}

.field-label {
  font-size: 0.9rem;
  font-weight: 600;
  color: var(--ink);
}

.field-input {
  width: 100%;
  box-sizing: border-box;
  padding: 12px 14px;
  border: 1px solid var(--line, #d8dee8);
  border-radius: 10px;
  font-family: inherit;
  font-size: 16px;
  color: var(--ink);
}

.field-input:focus {
  outline: none;
  border-color: rgb(48 88 190 / 55%);
  box-shadow: 0 0 0 3px rgb(48 88 190 / 12%);
}

.signature-hint {
  font-size: 0.74rem;
  color: var(--muted);
}

.panel-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
  margin-top: 24px;
}

.btn-primary,
.btn-secondary {
  min-height: 44px;
  padding: 12px 20px;
  border-radius: 10px;
  font-family: inherit;
  font-size: 0.92rem;
  font-weight: 650;
  cursor: pointer;
}

.btn-primary {
  border: 1px solid #1e3a8a;
  background-color: #1e3a8a;
  color: #fff;
}

.btn-primary:disabled {
  opacity: 0.6;
  cursor: default;
}

.btn-secondary {
  border: 1px solid var(--line, #d8dee8);
  background-color: #fff;
  color: var(--ink);
}

.signed-banner {
  margin-bottom: 18px;
  padding: 12px 14px;
  border-radius: 10px;
  background-color: #e7f6ec;
  font-size: 0.85rem;
  color: #136635;
}

.empty-state {
  padding: 28px;
  border: 1px dashed var(--line, #d8dee8);
  border-radius: 14px;
  text-align: center;
  font-size: 0.9rem;
  color: var(--muted);
}

@media (max-width: 640px) {
  .waivers-page {
    padding: 14px;
  }

  .toggle-btn {
    min-height: 44px;
  }

  .waivers-page.role-advisor .toggle-btn {
    min-width: 0;
    flex: 1 1 auto;
  }

  .waiver-card {
    flex-direction: column;
    gap: 10px;
  }

  .card-side {
    flex-direction: row;
    align-items: center;
    gap: 8px;
  }

  .panel-actions .btn-primary,
  .panel-actions .btn-secondary {
    flex: 1 1 100%;
    min-width: 0;
  }

  .waiver-panel {
    padding: 16px;
  }
}
</style>
