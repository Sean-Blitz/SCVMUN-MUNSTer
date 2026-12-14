<template>
  <div class="waivers-tab">
    <!-- SEGMENTED CONTROL: forms vs signatures -->
    <div class="segmented">
      <button :class="['seg-btn', { active: pane === 'forms' }]" @click="switchPane('forms')">
        Forms
      </button>
      <button :class="['seg-btn', { active: pane === 'signatures' }]" @click="switchPane('signatures')">
        Signatures
        <span class="seg-count">{{ signatures.length }}</span>
      </button>
    </div>

    <!-- ============================================================ FORMS -->
    <template v-if="pane === 'forms'">
      <div class="section-head">
        <p class="section-desc">
          A form is a set of questions plus who must sign it. Editing the questions creates a new
          version; people who have already signed keep the version they agreed to.
        </p>
        <button class="btn-new" @click="createForm">+ New form</button>
      </div>

      <div v-if="loading" class="empty-state">Loading forms…</div>
      <div v-else-if="!forms.length" class="empty-state">No waiver forms yet.</div>
      <div v-else class="form-list">
        <div v-for="form in forms" :key="form.id" class="form-row" :class="{ 'is-archived': !form.active }">
          <div class="form-main">
            <span class="form-title">
              {{ form.title }}
              <span v-if="!form.active" class="archived-chip">Archived</span>
            </span>
            <span class="form-meta">
              {{ audienceLabel(form.audience) }} · v{{ form.version }} ·
              {{ form.questionCount }} question{{ form.questionCount === 1 ? '' : 's' }} ·
              {{ form.signatureCount }} signature{{ form.signatureCount === 1 ? '' : 's' }}
              <template v-if="form.dueAt"> · due {{ formatDate(form.dueAt) }}</template>
            </span>
          </div>
          <div class="form-actions">
            <button class="btn-mini" @click="editForm(form.id)">Edit</button>
            <button class="btn-mini" @click="toggleActive(form)">
              {{ form.active ? 'Archive' : 'Unarchive' }}
            </button>
            <button
              class="btn-mini btn-danger-mini"
              :disabled="form.signatureCount > 0"
              :title="form.signatureCount > 0 ? 'Archive it instead: signatures exist' : 'Delete this form'"
              @click="removeForm(form)"
            >
              Delete
            </button>
          </div>
        </div>
      </div>
    </template>

    <!-- ======================================================= SIGNATURES -->
    <template v-else>
      <div class="section-head">
        <p class="section-desc">
          Every signature, sorted by school. Check that the typed name matches the person before
          treating a waiver as valid.
        </p>
      </div>

      <div class="filters">
        <input
          v-model="search"
          class="filter-input"
          type="search"
          placeholder="Search school, person or signature name"
        />
        <select v-model="formFilter" class="filter-input">
          <option value="">All forms</option>
          <option v-for="form in forms" :key="form.id" :value="form.id">{{ form.title }}</option>
        </select>
      </div>

      <div v-if="loading" class="empty-state">Loading signatures…</div>
      <div v-else-if="!filteredSignatures.length" class="empty-state">
        No signatures yet{{ search || formFilter ? ' for this filter' : '' }}.
      </div>
      <div v-else class="signature-list">
        <div
          v-for="(row, index) in filteredSignatures"
          :key="row.id"
          class="signature-row"
          :class="{ 'is-overdue': row.overdue }"
        >
          <div class="sig-school" v-if="index === 0 || filteredSignatures[index - 1].school !== row.school">
            {{ row.school }}
          </div>
          <button class="sig-body" @click="openSignature(row.id)">
            <span class="sig-person">
              {{ row.person }}
              <span class="role-chip" :class="row.role">{{ row.role }}</span>
            </span>
            <span class="sig-form">{{ row.formTitle }}</span>
            <span
              v-for="sig in rowSignatures(row)"
              :key="sig.id"
              class="sig-name"
            >
              <span class="sig-label">{{ sig.label }}</span>
              <strong>{{ sig.name }}</strong>
            </span>
            <span class="sig-meta">
              {{ formatDate(row.signedAt) }}
              <template v-if="row.amendedAt"> · amended {{ formatDate(row.amendedAt) }}</template>
              <template v-if="row.overdue"> · <span class="overdue-text">overdue</span></template>
            </span>
          </button>
          <span class="sig-chevron" aria-hidden="true">›</span>
        </div>
      </div>
    </template>

    <!-- ========================================================== EDITOR -->
    <div v-if="draft" class="overlay">
      <div class="sheet">
        <header class="sheet-head">
          <h2>{{ draft.isNew ? 'New waiver form' : 'Edit waiver form' }}</h2>
          <button class="btn-close" @click="closeEditor">✕</button>
        </header>

        <div class="sheet-body">
          <label class="field">
            <span class="field-label">Title</span>
            <input v-model="draft.title" class="text-input" type="text" maxlength="120" />
          </label>

          <label class="field">
            <span class="field-label">Description</span>
            <textarea v-model="draft.description" class="text-input" rows="3" maxlength="1000"></textarea>
          </label>

          <label class="field">
            <span class="field-label">What they agree to (shown above the signature)</span>
            <textarea
              v-model="draft.agreement"
              class="text-input"
              rows="3"
              maxlength="2000"
              placeholder="I confirm that the information above is accurate and agree to …"
            ></textarea>
          </label>

          <div class="field-row">
            <label class="field">
              <span class="field-label">Who must sign</span>
              <select v-model="draft.audience" class="text-input">
                <option value="delegate">Delegates</option>
                <option value="advisor">Advisors</option>
                <option value="both">Delegates &amp; advisors</option>
              </select>
            </label>
            <label class="field">
              <span class="field-label">Due date (advisory)</span>
              <input v-model="draft.dueAt" class="text-input" type="date" />
            </label>
          </div>

          <div class="questions-head">
            <span class="field-label">Signatures</span>
            <button
              class="btn-mini"
              :disabled="draft.signatures.length >= 10"
              @click="addSignature"
            >
              + Add signature
            </button>
          </div>
          <p class="section-desc">
            Each line is typed by the signer. Its label appears to the left of the signature.
          </p>
          <div
            v-for="(signature, index) in draft.signatures"
            :key="signature.id"
            class="question-row"
          >
            <input
              v-model="signature.label"
              class="text-input q-label"
              type="text"
              maxlength="120"
              placeholder="Signature label (e.g. Parent signature)"
            />
            <button
              class="btn-mini btn-danger-mini"
              :disabled="draft.signatures.length === 1"
              :title="draft.signatures.length === 1 ? 'A form needs at least one signature' : 'Remove this signature'"
              @click="removeSignatureSlot(index)"
            >
              ✕
            </button>
          </div>

          <div class="questions-head">
            <span class="field-label">Questions</span>
            <button class="btn-mini" @click="addQuestion">+ Add question</button>
          </div>

          <div v-for="(question, index) in draft.questions" :key="question.id" class="question-row">
            <input v-model="question.label" class="text-input q-label" type="text" maxlength="300" placeholder="Question text" />
            <select v-model="question.type" class="text-input q-type">
              <option value="short">Short answer</option>
              <option value="long">Long answer</option>
            </select>
            <label class="q-required">
              <input v-model="question.required" type="checkbox" />
              Required
            </label>
            <div class="q-order">
              <button class="btn-mini" :disabled="index === 0" @click="move(index, -1)">↑</button>
              <button class="btn-mini" :disabled="index === draft.questions.length - 1" @click="move(index, 1)">↓</button>
              <button class="btn-mini btn-danger-mini" @click="removeQuestion(index)">✕</button>
            </div>
          </div>

          <div v-if="structuralChange && draft.signatureCount > 0" class="warning-banner">
            <strong>{{ draft.signatureCount }} people have already signed this form.</strong>
            <p>
              Their answers and their version are kept. Anyone who has not signed will see this new
              version. This is what changes:
            </p>
            <ul>
              <li v-for="change in changeSummary" :key="change">{{ change }}</li>
            </ul>
          </div>

          <div v-if="editorError" class="error-banner">{{ editorError }}</div>
        </div>

        <footer class="sheet-foot">
          <button class="btn-secondary" @click="closeEditor">Cancel</button>
          <button class="btn-primary" :disabled="saving" @click="save">
            {{ saving ? 'Saving…' : 'Save form' }}
          </button>
        </footer>
      </div>
    </div>

    <!-- ================================================= SIGNATURE DETAIL -->
    <div v-if="detail" class="overlay">
      <div class="sheet">
        <header class="sheet-head">
          <div>
            <h2>{{ detail.signature.person }}</h2>
            <span class="sheet-sub">
              {{ detail.signature.school }} · {{ detail.form.title }}
            </span>
          </div>
          <button class="btn-close" @click="closeDetail">✕</button>
        </header>

        <!-- VERSION SWITCHER: every version the form has had, current one labelled -->
        <div class="version-bar">
          <button
            v-for="version in detail.versions"
            :key="version.version"
            :class="['version-btn', { active: selectedVersion === version.version }]"
            @click="selectedVersion = version.version"
          >
            {{ version.label }}
            <span v-if="version.isCurrent" class="version-current">current</span>
          </button>
        </div>

        <div class="sheet-body">
          <div class="detail-meta">
            <span>Signed under {{ versionLabel(detail.signature.formVersion) }}</span>
            <span>Signed {{ formatDate(detail.signature.signedAt) }}</span>
            <span v-if="detail.signature.amendedAt">
              Amended {{ formatDate(detail.signature.amendedAt) }}
              ({{ detail.signature.amendments.length }} earlier submission{{ detail.signature.amendments.length === 1 ? '' : 's' }} kept)
            </span>
          </div>

          <div v-if="selectedVersionData" class="version-text">
            <p v-if="selectedVersionData.description" class="version-para">
              {{ selectedVersionData.description }}
            </p>
            <p v-if="selectedVersionData.agreement" class="version-agreement">
              {{ selectedVersionData.agreement }}
            </p>
          </div>

          <div v-if="selectedVersion !== detail.signature.formVersion" class="viewing-note">
            You are viewing {{ versionLabel(selectedVersion) }} for reference. This person signed
            {{ versionLabel(detail.signature.formVersion) }}.
          </div>

          <div class="detail-signatures">
            <div
              v-for="sig in detail.signature.signatures"
              :key="sig.id"
              class="detail-signature"
            >
              <span class="sig-label">{{ sig.label }}</span>
              <strong>{{ sig.name }}</strong>
            </div>
          </div>

          <div class="answers">
            <div v-for="question in selectedQuestions" :key="question.id" class="answer-row">
              <span class="answer-label">{{ question.label }}</span>
              <span class="answer-value" :class="{ 'is-empty': !detail.signature.answers[question.id] }">
                {{ detail.signature.answers[question.id] || 'No answer' }}
              </span>
            </div>
          </div>
        </div>

        <footer class="sheet-foot">
          <button class="btn-danger" @click="removeSignature">
            Delete signature
          </button>
          <button class="btn-secondary" @click="closeDetail">Close</button>
        </footer>
      </div>
    </div>
  </div>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'
import apiClient from '@/api/client'
import { useToastStore } from '@/stores/toast'

const audienceLabel = (audience) =>
  ({ delegate: 'Delegates', advisor: 'Advisors', both: 'Delegates & advisors' }[audience] || audience)

const rowSignatures = (row) =>
  row.signatures?.length
    ? row.signatures
    : [{ id: 'signature', label: 'Signature', name: row.signatureName }]

// The server's own message ("3 people have already signed…") is the useful one.
const apiMessage = (error, fallback) => error?.response?.data?.message || fallback

const toastStore = useToastStore()

const pane = ref('forms')
const forms = ref([])
const signatures = ref([])
const loading = ref(false)
const search = ref('')
const formFilter = ref('')

const draft = ref(null)
const originalQuestions = ref([])
const originalMeta = ref(null)
const saving = ref(false)
const editorError = ref('')

const detail = ref(null)
const selectedVersion = ref(null)

function formatDate(value) {
  if (!value) return ''
  const date = new Date(value.length === 10 ? `${value}T00:00:00` : value)
  if (Number.isNaN(date.getTime())) return value
  return date.toLocaleDateString(undefined, { day: 'numeric', month: 'short', year: 'numeric' })
}

const versionLabel = (number) => `v${number}`

async function load() {
  loading.value = true
  try {
    const [formList, signatureList] = await Promise.all([
      apiClient.get('/admin/waivers'),
      apiClient.get('/admin/waivers/signatures')
    ])
    forms.value = formList.data
    signatures.value = signatureList.data
  } catch (error) {
    toastStore.showToast(apiMessage(error, 'Could not load waivers.'), 'error')
  } finally {
    loading.value = false
  }
}

function switchPane(next) {
  pane.value = next
}

const filteredSignatures = computed(() => {
  const term = search.value.trim().toLowerCase()
  return signatures.value.filter((row) => {
    if (formFilter.value && row.formId !== Number(formFilter.value)) return false
    if (!term) return true
    return [
      row.school,
      row.person,
      row.formTitle,
      ...(row.signatures || []).flatMap((sig) => [sig.label, sig.name]),
      row.signatureName
    ]
      .join(' ')
      .toLowerCase()
      .includes(term)
  })
})

// --- editor -------------------------------------------------------------------

// Every change to what a signer reads is a new version on the server, so the warning has to
// watch the wording too - not just the questions.
// The wording and the questions together. They are passed separately because the draft holds
// its own question array while the saved wording lives in `originalMeta`.
const contentKey = (meta, questions) =>
  JSON.stringify([
    meta.title,
    meta.description,
    meta.agreement,
    meta.audience,
    (meta.signatures || []).map((sig) => [sig.id, sig.label]),
    (questions || []).map((q) => [q.id, q.label, q.type, q.required])
  ])

const structuralChange = computed(
  () =>
    Boolean(draft.value && originalMeta.value) &&
    contentKey(draft.value, draft.value.questions) !==
      contentKey(originalMeta.value, originalQuestions.value)
)

const changeSummary = computed(() => {
  if (!draft.value) return []
  const before = new Map(originalQuestions.value.map((q) => [q.id, q]))
  const after = new Map(draft.value.questions.map((q) => [q.id, q]))
  const changes = []

  for (const [id, question] of after) {
    const old = before.get(id)
    if (!old) changes.push(`Added: “${question.label}” — nobody who signed has seen it`)
    else if (old.required !== question.required)
      changes.push(`“${question.label}” is now ${question.required ? 'required' : 'optional'}`)
    else if (old.type !== question.type)
      changes.push(`“${question.label}” changed to a ${question.type === 'long' ? 'long' : 'short'} answer`)
    else if (old.label !== question.label)
      changes.push(`Question renamed to “${question.label}”`)
  }
  for (const [id, old] of before) {
    if (!after.has(id)) changes.push(`Removed: “${old.label}” — existing answers to it are kept but hidden`)
  }

  const meta = originalMeta.value
  if (meta) {
    if (meta.title !== draft.value.title) changes.push(`Title changed to “${draft.value.title}”`)
    if (meta.description !== draft.value.description) changes.push('Description changed')
    if ((meta.agreement || '') !== (draft.value.agreement || '')) changes.push('Agreement wording changed')
    if (meta.audience !== draft.value.audience) changes.push('Audience changed')
    const beforeSlots = new Map((meta.signatures || []).map((sig) => [sig.id, sig]))
    for (const signature of draft.value.signatures || []) {
      const old = beforeSlots.get(signature.id)
      if (!old) changes.push(`Signature line added: “${signature.label}”`)
      else if (old.label !== signature.label)
        changes.push(`Signature line renamed to “${signature.label}”`)
    }
    const afterSlotIds = new Set((draft.value.signatures || []).map((sig) => sig.id))
    for (const old of meta.signatures || []) {
      if (!afterSlotIds.has(old.id))
        changes.push(`Signature line removed: “${old.label}” — its names stay on existing signatures`)
    }
  }
  return changes.length ? changes : ['No change detected']
})

function createForm() {
  originalQuestions.value = []
  originalMeta.value = null
  editorError.value = ''
  draft.value = {
    isNew: true,
    title: '',
    description: '',
    agreement: '',
    audience: 'delegate',
    dueAt: '',
    questions: [newQuestion()],
    signatures: [newSignature()],
    signatureCount: 0
  }
}

async function editForm(id) {
  editorError.value = ''
  const form = (await apiClient.get(`/admin/waivers/${id}`)).data
  originalQuestions.value = JSON.parse(JSON.stringify(form.questions))
  originalMeta.value = {
    title: form.title,
    description: form.description,
    agreement: form.agreement || '',
    audience: form.audience,
    signatures: JSON.parse(JSON.stringify(form.signatures || []))
  }
  draft.value = {
    isNew: false,
    id: form.id,
    title: form.title,
    description: form.description,
    agreement: form.agreement || '',
    audience: form.audience,
    dueAt: form.dueAt || '',
    questions: JSON.parse(JSON.stringify(form.questions)),
    signatures: JSON.parse(JSON.stringify(form.signatures || [])),
    signatureCount: form.signatureCount,
    version: form.version
  }
}

function newSignature() {
  return {
    id: `sig_${Math.random().toString(36).slice(2, 8)}`,
    label: 'Signature'
  }
}

function addSignature() {
  draft.value.signatures.push(newSignature())
}

function removeSignatureSlot(index) {
  if (draft.value.signatures.length <= 1) return
  draft.value.signatures.splice(index, 1)
}

function newQuestion() {
  return {
    id: `q_${Math.random().toString(36).slice(2, 8)}`,
    label: '',
    type: 'short',
    required: false
  }
}

function addQuestion() {
  draft.value.questions.push(newQuestion())
}

function removeQuestion(index) {
  draft.value.questions.splice(index, 1)
}

function move(index, delta) {
  const questions = draft.value.questions
  const target = index + delta
  if (target < 0 || target >= questions.length) return
  const [row] = questions.splice(index, 1)
  questions.splice(target, 0, row)
}

function closeEditor() {
  draft.value = null
  editorError.value = ''
}

async function save() {
  if (!draft.value.title.trim()) {
    editorError.value = 'A title is required.'
    return
  }
  if (draft.value.questions.some((question) => !question.label.trim())) {
    editorError.value = 'Every question needs text.'
    return
  }
  if (
    !draft.value.signatures.length ||
    draft.value.signatures.some((signature) => !signature.label.trim())
  ) {
    editorError.value = 'Every signature line needs a label.'
    return
  }
  saving.value = true
  editorError.value = ''
  try {
    const { isNew, signatureCount, ...payload } = draft.value
    const body = {
      ...payload,
      dueAt: payload.dueAt || null,
      // Only an update can need the guard; a new form has no signatures.
      confirmSigned:
        !isNew && structuralChange.value && signatureCount > 0 ? signatureCount : undefined
    }
    if (isNew) await apiClient.post('/admin/waivers', body)
    else await apiClient.put(`/admin/waivers/${payload.id}`, body)
    toastStore.showToast('The waiver form has been saved.', 'success')
    closeEditor()
    await load()
  } catch (error) {
    editorError.value = apiMessage(error, 'Could not save the form.')
  } finally {
    saving.value = false
  }
}

async function toggleActive(form) {
  try {
    await apiClient.patch(`/admin/waivers/${form.id}`, { active: !form.active })
    await load()
  } catch (error) {
    toastStore.showToast(apiMessage(error, 'Could not update the form.'), 'error')
  }
}

async function removeForm(form) {
  if (!window.confirm(`Delete “${form.title}”? This cannot be undone.`)) return
  try {
    await apiClient.delete(`/admin/waivers/${form.id}`)
    toastStore.showToast('The form has been deleted.', 'success')
    await load()
  } catch (error) {
    toastStore.showToast(apiMessage(error, 'Could not delete the form.'), 'error')
  }
}

// --- signature detail ----------------------------------------------------------

async function openSignature(id) {
  const data = (await apiClient.get(`/admin/waivers/signatures/${id}`)).data
  detail.value = data
  selectedVersion.value = data.signature.formVersion
}

const selectedVersionData = computed(() => {
  if (!detail.value) return null
  return detail.value.versions.find((row) => row.version === selectedVersion.value) || null
})

const selectedQuestions = computed(() => selectedVersionData.value?.questions || [])

function closeDetail() {
  detail.value = null
  selectedVersion.value = null
}

async function removeSignature() {
  const row = detail.value?.signature
  if (!row) return
  if (
    !window.confirm(
      `Delete ${row.person}'s signature for “${detail.value.form.title}”?\n\n` +
        'They will be able to sign again. The current answers and their amendment history are removed.'
    )
  )
    return
  try {
    await apiClient.delete(`/admin/waivers/signatures/${row.id}`)
    toastStore.showToast('The signature has been deleted.', 'success')
    closeDetail()
    await load()
  } catch (error) {
    toastStore.showToast(apiMessage(error, 'Could not delete the signature.'), 'error')
  }
}

onMounted(load)
</script>

<style scoped>
.waivers-tab {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.segmented {
  display: inline-flex;
  gap: 4px;
  padding: 4px;
  border: 1px solid var(--line);
  border-radius: 999px;
  background-color: #fff;
  align-self: flex-start;
}

.seg-btn {
  display: flex;
  align-items: center;
  gap: 7px;
  padding: 8px 16px;
  border: none;
  border-radius: 999px;
  background: none;
  font-family: inherit;
  font-size: 0.85rem;
  font-weight: 600;
  color: var(--muted);
  cursor: pointer;
}

.seg-btn.active {
  background-color: rgb(48 88 190 / 9%);
  color: #1e3a8a;
}

.seg-count {
  padding: 1px 7px;
  border-radius: 999px;
  background-color: #eef2f9;
  font-size: 0.72rem;
  font-variant-numeric: tabular-nums;
}

.section-head {
  display: flex;
  flex-wrap: wrap;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
}

.section-desc {
  margin: 0;
  max-width: 62ch;
  font-size: 0.85rem;
  line-height: 1.5;
  color: var(--muted);
}

.btn-new,
.btn-mini,
.btn-primary,
.btn-secondary,
.btn-danger {
  min-height: 36px;
  padding: 8px 14px;
  border-radius: 9px;
  font-family: inherit;
  font-size: 0.83rem;
  font-weight: 600;
  cursor: pointer;
}

.btn-new,
.btn-primary {
  border: 1px solid #1e3a8a;
  background-color: #1e3a8a;
  color: #fff;
}

.btn-secondary {
  border: 1px solid var(--line);
  background-color: #fff;
  color: var(--ink);
}

.btn-mini {
  border: 1px solid var(--line);
  background-color: #fff;
  font-size: 0.78rem;
  padding: 6px 10px;
  color: var(--ink);
}

.btn-danger,
.btn-danger-mini {
  border: 1px solid rgb(180 35 24 / 35%);
  background-color: #fff;
  color: #b42318;
}

.btn-danger-mini:disabled {
  opacity: 0.45;
  cursor: default;
}

.form-list,
.signature-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.form-row,
.signature-row {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 14px 16px;
  border: 1px solid var(--line);
  border-radius: 12px;
  background-color: #fff;
}

.form-row.is-archived {
  opacity: 0.72;
}

.signature-row {
  flex-wrap: wrap;
}

.signature-row.is-overdue {
  border-left: 3px solid #b42318;
}

.form-main {
  display: flex;
  flex-direction: column;
  gap: 4px;
  min-width: 0;
  flex: 1;
}

.form-title {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 0.94rem;
  font-weight: 650;
  color: var(--ink);
}

.form-meta,
.sig-meta {
  font-size: 0.76rem;
  color: var(--muted);
}

.archived-chip,
.role-chip {
  padding: 2px 8px;
  border-radius: 999px;
  background-color: #eef2f9;
  font-size: 0.66rem;
  font-weight: 700;
  letter-spacing: 0.06em;
  text-transform: uppercase;
  color: var(--muted);
}

.role-chip.advisor {
  background-color: #eef2ff;
  color: #3730a3;
}

.form-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}

.filters {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.filter-input,
.text-input {
  width: 100%;
  box-sizing: border-box;
  padding: 10px 12px;
  border: 1px solid var(--line);
  border-radius: 9px;
  font-family: inherit;
  font-size: 16px;
  color: var(--ink);
}

.filters .filter-input {
  flex: 1 1 220px;
  width: auto;
}

/* The select is a filter too, but it does not need the search box's share of the row. */
.filters select.filter-input {
  flex: 0 1 240px;
}

.sig-school {
  flex-basis: 100%;
  margin-top: 6px;
  font-size: 0.74rem;
  font-weight: 700;
  letter-spacing: 0.12em;
  text-transform: uppercase;
  color: var(--muted);
}

.sig-body {
  display: grid;
  grid-template-columns: 1.1fr 1.3fr 1fr;
  align-items: center;
  gap: 4px 14px;
  flex: 1;
  border: none;
  background: none;
  padding: 0;
  text-align: left;
  font-family: inherit;
  cursor: pointer;
}

.sig-person {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 0.9rem;
  font-weight: 650;
  color: var(--ink);
}

.sig-form,
.sig-label {
  margin-right: 6px;
  font-size: 0.76rem;
  font-weight: 600;
  letter-spacing: 0.02em;
  color: var(--muted);
}

.detail-signatures {
  display: flex;
  flex-direction: column;
  gap: 8px;
  margin: 0 0 18px;
}

.detail-signature {
  display: flex;
  align-items: baseline;
  gap: 6px;
}

.sig-name {
  font-size: 0.8rem;
  color: var(--muted);
}

.sig-name strong {
  color: var(--ink);
}

.sig-meta {
  grid-column: 1 / -1;
}

.overdue-text {
  color: #b42318;
  font-weight: 600;
}

.sig-chevron {
  font-size: 1.3rem;
  color: var(--muted);
}

.empty-state {
  padding: 26px;
  border: 1px dashed var(--line);
  border-radius: 12px;
  text-align: center;
  font-size: 0.88rem;
  color: var(--muted);
}

/* --- overlays ------------------------------------------------------------ */

.overlay {
  position: fixed;
  inset: 0;
  z-index: 1200;
  display: flex;
  align-items: flex-start;
  justify-content: center;
  padding: clamp(0px, 4vh, 48px) 16px;
  background-color: rgb(3 4 94 / 45%);
  overflow-y: auto;
}

.sheet {
  display: flex;
  flex-direction: column;
  width: min(820px, 100%);
  max-height: calc(100vh - 32px);
  border-radius: 16px;
  background-color: #fff;
  box-shadow: 0 30px 80px -40px rgb(3 4 94 / 70%);
}

.sheet-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
  padding: 18px 20px;
  border-bottom: 1px solid var(--line);
}

.sheet-head h2 {
  margin: 0;
  font-size: 1.05rem;
  color: var(--ink);
}

.sheet-sub {
  font-size: 0.78rem;
  color: var(--muted);
}

.btn-close {
  border: none;
  background: none;
  font-size: 1rem;
  color: var(--muted);
  cursor: pointer;
}

.sheet-body {
  display: flex;
  flex-direction: column;
  gap: 16px;
  padding: 18px 20px;
  overflow-y: auto;
}

.sheet-foot {
  display: flex;
  justify-content: space-between;
  gap: 10px;
  padding: 14px 20px;
  border-top: 1px solid var(--line);
}

.field {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.field-row {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 12px;
}

.field-label {
  font-size: 0.78rem;
  font-weight: 700;
  letter-spacing: 0.06em;
  text-transform: uppercase;
  color: var(--muted);
}

.questions-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-top: 4px;
}

.question-row {
  display: grid;
  grid-template-columns: 1fr 150px 110px auto;
  align-items: center;
  gap: 8px;
  padding: 10px;
  border: 1px solid var(--line);
  border-radius: 10px;
}

.q-required {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 0.8rem;
  color: var(--ink);
}

.q-order {
  display: flex;
  gap: 4px;
}

.warning-banner {
  padding: 14px 16px;
  border: 1px solid rgb(180 98 24 / 35%);
  border-radius: 10px;
  background-color: #fff8ec;
  font-size: 0.84rem;
  line-height: 1.5;
  color: #7a4b12;
}

.warning-banner p {
  margin: 6px 0;
}

.warning-banner ul {
  margin: 0;
  padding-left: 18px;
}

.error-banner {
  padding: 12px 14px;
  border: 1px solid rgb(180 35 24 / 30%);
  border-radius: 10px;
  background-color: #fdecea;
  font-size: 0.84rem;
  color: #7a1c12;
}

/* --- version switcher + answers ----------------------------------------- */

.version-bar {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  padding: 12px 20px;
  border-bottom: 1px solid var(--line);
  background-color: #f8fafc;
}

.version-btn {
  display: flex;
  align-items: center;
  gap: 6px;
  min-height: 36px;
  padding: 6px 12px;
  border: 1px solid var(--line);
  border-radius: 999px;
  background-color: #fff;
  font-family: inherit;
  font-size: 0.8rem;
  font-weight: 650;
  color: var(--ink);
  cursor: pointer;
}

.version-btn.active {
  border-color: #1e3a8a;
  background-color: rgb(30 58 138 / 8%);
  color: #1e3a8a;
}

.version-current {
  font-size: 0.64rem;
  font-weight: 700;
  letter-spacing: 0.06em;
  text-transform: uppercase;
  color: var(--muted);
}

.detail-meta {
  display: flex;
  flex-wrap: wrap;
  gap: 6px 16px;
  font-size: 0.78rem;
  color: var(--muted);
}

.version-text {
  display: flex;
  flex-direction: column;
  gap: 8px;
  padding-bottom: 12px;
  border-bottom: 1px solid var(--line);
}

.version-para {
  margin: 0;
  font-size: 0.86rem;
  line-height: 1.5;
  color: var(--muted);
}

.version-agreement {
  margin: 0;
  padding: 12px 14px;
  border-radius: 10px;
  background-color: #f8fafc;
  font-size: 0.86rem;
  line-height: 1.5;
  color: var(--ink);
  white-space: pre-wrap;
}

.viewing-note {
  padding: 10px 12px;
  border-radius: 9px;
  background-color: #f3f6fb;
  font-size: 0.8rem;
  color: #1e3a8a;
}

.answers {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.answer-row {
  display: flex;
  flex-direction: column;
  gap: 4px;
  padding-bottom: 10px;
  border-bottom: 1px solid var(--line);
}

.answer-label {
  font-size: 0.76rem;
  font-weight: 700;
  letter-spacing: 0.04em;
  text-transform: uppercase;
  color: var(--muted);
}

.answer-value {
  font-size: 0.92rem;
  line-height: 1.5;
  color: var(--ink);
  white-space: pre-wrap;
}

.answer-value.is-empty {
  font-style: italic;
  color: var(--muted);
}

@media (max-width: 760px) {
  .form-row {
    flex-direction: column;
    align-items: stretch;
  }

  .sig-body {
    grid-template-columns: 1fr;
  }

  .field-row {
    grid-template-columns: 1fr;
  }

  .question-row {
    grid-template-columns: 1fr;
    gap: 6px;
  }

  .q-order {
    justify-content: flex-end;
  }

  .overlay {
    padding: 0;
  }

  .sheet {
    width: 100%;
    max-height: 100vh;
    border-radius: 0;
  }

  .sheet-foot {
    flex-direction: column-reverse;
  }

  .sheet-foot button {
    width: 100%;
  }
}
</style>
