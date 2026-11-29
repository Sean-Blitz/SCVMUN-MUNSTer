<template>
<!-- The two entry points share a row: create the school on the left (it carries the long
     form, so it gets most of the width), mint its delegate hashes on the right. Side by side
     so neither has to be scrolled to find the other. -->
<div class="schools-top-grid">
<!-- CREATE A SCHOOL (and its advisor account) -->
<div class="section-card">
  <h2>Create a School</h2>
  <p class="section-desc">
    Creating a school also creates its advisor account and the advisor's login hash. The advisor
    claims that hash through "First-Time Register", just as a delegate would. Once the school
    exists, you can generate delegate hashes on the right.
  </p>

  <div class="school-fields">
    <div class="field-pair">
      <label class="field-label" for="new-school-name">School name</label>
      <input id="new-school-name" v-model="newSchool.school_name" class="text-input" type="text" placeholder="e.g. Lincoln High School" />
    </div>
    <div class="field-pair">
      <label class="field-label" for="new-school-address">Address</label>
      <input id="new-school-address" v-model="newSchool.school_address" class="text-input" type="text" placeholder="1 Main St" />
    </div>
    <div class="field-pair">
      <label class="field-label" for="new-school-city">City</label>
      <input id="new-school-city" v-model="newSchool.city" class="text-input" type="text" placeholder="San Jose" />
    </div>
    <div class="field-pair">
      <label class="field-label" for="new-school-state">State</label>
      <input id="new-school-state" v-model="newSchool.state" class="text-input" type="text" placeholder="CA" />
    </div>
    <div class="field-pair">
      <label class="field-label" for="new-school-zip">ZIP</label>
      <input id="new-school-zip" v-model="newSchool.zip_code" class="text-input" type="text" placeholder="95112" />
    </div>
    <div class="field-pair">
      <label class="field-label" for="new-school-payment">Payment status</label>
      <select id="new-school-payment" v-model="newSchool.payment_status" class="text-input">
        <option value="unpaid">unpaid</option>
        <option value="partially paid">partially paid</option>
        <option value="paid">paid</option>
      </select>
    </div>
    <div class="field-pair">
      <label class="field-label" for="new-school-advisor">Advisor name</label>
      <input id="new-school-advisor" v-model="newSchool.advisor_name" class="text-input" type="text" placeholder="Jane Doe" />
    </div>
    <div class="field-pair">
      <label class="field-label" for="new-school-advisor-email">Advisor email</label>
      <input id="new-school-advisor-email" v-model="newSchool.advisor_email" class="text-input" type="text" placeholder="jane@school.edu" />
    </div>
    <div class="field-pair">
      <label class="field-label" for="new-school-advisor-phone">Advisor phone</label>
      <input id="new-school-advisor-phone" v-model="newSchool.advisor_phone" class="text-input" type="text" placeholder="555-0100" />
    </div>
    <div class="field-pair">
      <label class="field-label" for="new-school-head">Head delegate</label>
      <input id="new-school-head" v-model="newSchool.head_delegate_name" class="text-input" type="text" placeholder="Alex Smith" />
    </div>
    <div class="field-pair">
      <label class="field-label" for="new-school-head-email">Head delegate email</label>
      <input id="new-school-head-email" v-model="newSchool.head_delegate_email" class="text-input" type="text" placeholder="alex@school.edu" />
    </div>
    <div class="field-pair">
      <label class="field-label" for="new-school-head-phone">Head delegate phone</label>
      <input id="new-school-head-phone" v-model="newSchool.head_delegate_phone" class="text-input" type="text" placeholder="555-0101" />
    </div>
    <!-- Optional: the advisor's billing page renders this as a link, so a school created
         without one simply shows "No invoice available" until it is filled in above. -->
    <div class="field-pair">
      <label class="field-label" for="new-school-invoice">Invoice URL (optional)</label>
      <input id="new-school-invoice" v-model="newSchool.invoiceURL" class="text-input" type="text" placeholder="https://example.com/invoice.pdf" />
    </div>
  </div>

  <div class="row-actions">
    <button class="btn-refresh" :disabled="creatingSchool" @click="createSchool">
      {{ creatingSchool ? 'Creating...' : 'Create School & Issue Advisor Hash' }}
    </button>
  </div>

  <div v-if="createdSchool" class="hash-result">
    <h3>Advisor hash for {{ createdSchool.name }}</h3>
    <div class="hash-row">
      <span class="hash-name">{{ createdSchool.name }} (advisor)</span>
      <span class="hash-value">{{ createdSchool.advisor_hash }}</span>
      <button class="btn-copy" @click="copyHash(createdSchool.advisor_hash)">Copy</button>
    </div>
    <p class="section-desc">
      Hand this hash to the advisor. It stays visible in the school list below, but it cannot
      be reissued from this page.
    </p>
  </div>

  <div v-if="schools.length" class="school-list">
    <h3>Schools</h3>
    <div v-for="school in schools" :key="school.id" class="school-block">
      <div class="hash-row">
        <span class="hash-name">{{ school.name }}</span>
        <span class="hash-value">{{ school.advisor_hash || 'no advisor hash' }}</span>
        <button v-if="school.advisor_hash" class="btn-copy" @click="copyHash(school.advisor_hash)">Copy</button>
        <button
          class="btn-copy"
          :disabled="generatingForSchool === school.id"
          title="Creates a hash for each delegate row you filled in below, for this school"
          @click="generateHashesForSchool(school)"
        >
          {{ generatingForSchool === school.id ? 'Generating…' : 'Issue delegate hashes' }}
        </button>
      </div>
      <div v-if="delegateHashesBySchool[school.id]" class="hash-result">
        <div v-for="entry in delegateHashesBySchool[school.id]" :key="entry.name" class="hash-row">
          <span class="hash-name">{{ entry.name }}</span>
          <span class="hash-value">{{ entry.hash }}</span>
          <button class="btn-copy" @click="copyHash(entry.hash)">Copy</button>
        </div>
      </div>
    </div>
  </div>
</div>

<!-- GENERATE DELEGATE HASHES -->
<div class="section-card">
  <h2>Generate Hashes for New Delegates</h2>
  <p class="section-desc">
    Each row below becomes a delegate account with its own login hash, all belonging to the
    school you choose.
  </p>

  <label class="field-label" for="school-name">School</label>
  <select id="school-name" v-model="schoolName" class="text-input">
    <option value="">Choose a school…</option>
    <option v-for="school in schools" :key="school.id" :value="school.name">
      {{ school.name }}
    </option>
  </select>
  <div v-if="!schools.length" class="empty-state">
    No schools have been created yet.
  </div>

  <div class="form-rows">
    <div v-for="(row, index) in newDelegates" :key="index" class="form-row">
      <select v-model="row.committee" class="text-input" aria-label="Committee">
        <option value="">Choose a committee…</option>
        <option v-for="name in committeeNames" :key="name" :value="name">{{ name }}</option>
      </select>
      <input
        v-model="row.country"
        class="text-input"
        type="text"
        placeholder="Country"
        aria-label="Country"
      />
      <button class="btn-icon" title="Remove row" @click="removeDelegateRow(index)">
        <AppIcon name="close" :size="14" />
      </button>
    </div>
  </div>

  <!-- A delegate can only be minted into a committee that exists, and committees are
       created on their own tab rather than by typing a name here. -->
  <div v-if="!committeeNames.length" class="empty-state">
    No committees exist yet. Create one on the Committees tab first.
  </div>

  <div class="row-actions">
    <button class="btn-secondary" @click="addDelegateRow">+ Add delegate</button>
    <button class="btn-refresh" :disabled="generatingHashes" @click="generateHashes">
      {{ generatingHashes ? 'Generating...' : 'Generate Hashes' }}
    </button>
  </div>

  <div v-if="generatedHashes.length" class="hash-result">
    <h3>New Hashes</h3>
    <div v-for="entry in generatedHashes" :key="entry.name" class="hash-row">
      <span class="hash-name">{{ entry.name }}</span>
      <span class="hash-value">{{ entry.hash }}</span>
      <button class="btn-copy" @click="copyHash(entry.hash)">Copy</button>
    </div>
  </div>
</div>
</div>

<!-- PICKER -->
<div class="section-card">
  <h2>Existing Schools</h2>
  <p class="section-desc">
    Choosing a school loads its details below. Nothing is saved until you press Save changes.
  </p>
  <select
    id="existing-school"
    v-model="selectedSchoolId"
    class="text-input"
    @change="loadSchoolDetail"
  >
    <option :value="null">Choose a school…</option>
    <option v-for="school in schools" :key="school.id" :value="school.id">
      {{ school.name }}
    </option>
  </select>
  <div v-if="!schools.length" class="empty-state">
    No schools have been created yet.
  </div>
</div>

<!-- SCHOOL DETAILS -->
<div v-if="schoolDetail" class="section-card">
  <div class="card-header-action">
    <h2>{{ schoolDetail.school.school_name }}</h2>
    <button
      class="btn-refresh"
      :disabled="!schoolDirty || savingSchool"
      @click="saveSchool"
    >
      {{ savingSchool ? 'Saving...' : 'Save changes' }}
    </button>
  </div>
  <p class="section-desc">
    The advisor hash is shown for reference only; delegate hashes are reissued rather than typed.
  </p>

  <div class="school-fields">
    <div class="field-pair">
      <label class="field-label" for="edit-school-name">School name</label>
      <input id="edit-school-name" v-model="schoolDraft.school_name" class="text-input" type="text" />
    </div>
    <div class="field-pair">
      <label class="field-label" for="edit-school-address">Address</label>
      <input id="edit-school-address" v-model="schoolDraft.school_address" class="text-input" type="text" />
    </div>
    <div class="field-pair">
      <label class="field-label" for="edit-school-city">City</label>
      <input id="edit-school-city" v-model="schoolDraft.city" class="text-input" type="text" />
    </div>
    <div class="field-pair">
      <label class="field-label" for="edit-school-state">State</label>
      <input id="edit-school-state" v-model="schoolDraft.state" class="text-input" type="text" />
    </div>
    <div class="field-pair">
      <label class="field-label" for="edit-school-zip">ZIP</label>
      <input id="edit-school-zip" v-model="schoolDraft.zip_code" class="text-input" type="text" />
    </div>
    <div class="field-pair">
      <label class="field-label" for="edit-school-payment">Payment status</label>
      <select id="edit-school-payment" v-model="schoolDraft.payment_status" class="text-input">
        <option value="unpaid">unpaid</option>
        <option value="partially paid">partially paid</option>
        <option value="paid">paid</option>
      </select>
    </div>
    <div class="field-pair">
      <label class="field-label" for="edit-school-advisor">Advisor name</label>
      <input id="edit-school-advisor" v-model="schoolDraft.advisor_name" class="text-input" type="text" />
    </div>
    <div class="field-pair">
      <label class="field-label" for="edit-school-advisor-email">Advisor email</label>
      <input id="edit-school-advisor-email" v-model="schoolDraft.advisor_email" class="text-input" type="text" />
    </div>
    <div class="field-pair">
      <label class="field-label" for="edit-school-advisor-phone">Advisor phone</label>
      <input id="edit-school-advisor-phone" v-model="schoolDraft.advisor_phone" class="text-input" type="text" />
    </div>
    <div class="field-pair">
      <label class="field-label" for="edit-school-head">Head delegate</label>
      <input id="edit-school-head" v-model="schoolDraft.head_delegate_name" class="text-input" type="text" />
    </div>
    <div class="field-pair">
      <label class="field-label" for="edit-school-head-email">Head delegate email</label>
      <input id="edit-school-head-email" v-model="schoolDraft.head_delegate_email" class="text-input" type="text" />
    </div>
    <div class="field-pair">
      <label class="field-label" for="edit-school-head-phone">Head delegate phone</label>
      <input id="edit-school-head-phone" v-model="schoolDraft.head_delegate_phone" class="text-input" type="text" />
    </div>
    <div class="field-pair">
      <label class="field-label" for="edit-school-invoice">Invoice URL (optional)</label>
      <input id="edit-school-invoice" v-model="schoolDraft.invoiceURL" class="text-input" type="text" />
    </div>
  </div>

  <div class="hash-row">
    <span class="hash-name">Advisor hash</span>
    <span class="hash-value">{{ schoolDetail.advisor_hash || '—' }}</span>
    <button
      v-if="schoolDetail.advisor_hash"
      class="btn-copy"
      @click="copyHash(schoolDetail.advisor_hash)"
    >
      Copy
    </button>
  </div>

  <div class="row-actions">
    <button class="btn-danger" :disabled="deletingSchool" @click="deleteSchool">
      {{ deletingSchool ? 'Deleting...' : 'Delete this school' }}
    </button>
  </div>
</div>

<!-- DELEGATES -->
<div v-if="schoolDetail" class="section-card">
  <h2>Delegates ({{ schoolDetail.delegates.length }})</h2>
  <p class="section-desc">
    Press Save to apply country or committee changes. A reissued hash replaces the old one
    immediately.
  </p>

  <div v-if="!schoolDetail.delegates.length" class="empty-state">
    No delegates have been registered for this school yet.
  </div>
  <div v-else class="delegate-table">
    <div class="delegate-head">
      <span>Label</span>
      <span>Country</span>
      <span>Committee</span>
      <span>Paper</span>
      <span>Hash</span>
      <span></span>
    </div>
    <div v-for="row in delegateDrafts" :key="row.account_id" class="delegate-row">
      <span class="delegate-label">{{ row.name }}</span>
      <input v-model="row.country" class="text-input" type="text" />
      <input v-model="row.committee" class="text-input" type="text" />
      <span class="paper-badge" :class="'is-' + row.paper_status">
        {{ row.paper_status }}<template v-if="row.paper_grade"> · {{ row.paper_grade }}</template><template
          v-if="!row.has_paper && row.paper_status !== 'unsubmitted'"
        > (no file)</template>
      </span>
      <span class="hash-value">{{ row.hash }}</span>
      <div class="delegate-actions">
        <button
          class="btn-refresh"
          :disabled="!delegateDirty(row) || savingDelegateId === row.account_id"
          @click="saveDelegate(row)"
        >
          {{ savingDelegateId === row.account_id ? 'Saving...' : 'Save' }}
        </button>
        <button
          class="btn-copy"
          :disabled="reissuingId === row.account_id"
          @click="reissueHash(row)"
        >
          {{ reissuingId === row.account_id ? 'Reissuing...' : 'Reissue hash' }}
        </button>
        <button
          class="btn-copy"
          :disabled="resettingPasswordId === row.account_id"
          title="Clear their password so they can register again with this hash"
          @click="resetPassword(row)"
        >
          {{ resettingPasswordId === row.account_id ? 'Resetting...' : 'Reset password' }}
        </button>
        <button
          class="btn-danger"
          :disabled="deletingDelegateId === row.account_id"
          title="Delete this delegate, their account, hash and stored paper"
          @click="deleteDelegate(row)"
        >
          {{ deletingDelegateId === row.account_id ? 'Deleting...' : 'Delete' }}
        </button>
      </div>
    </div>
  </div>
</div>
<!-- ALL HASHES (the old "Look Up Hashes" card, minus the filter) -->
<div class="section-card">
  <div class="card-header-action">
    <h2>All Hashes</h2>
    <button class="btn-refresh" :disabled="loadingAllHashes" @click="loadAllHashes">
      <AppIcon name="refresh" />
      <span>{{ loadingAllHashes ? 'Loading...' : 'Load all hashes' }}</span>
    </button>
  </div>
  <p class="section-desc">
    Every delegate hash is collected here for handouts or spot checks. To reissue an individual
    hash, use Existing Schools above.
  </p>
  <div v-if="allHashes.length" class="hash-result">
    <div v-for="entry in allHashes" :key="entry.name" class="hash-row">
      <span class="hash-name">{{ entry.name }}</span>
      <span class="hash-value">{{ entry.hash }}</span>
      <button class="btn-copy" @click="copyHash(entry.hash)">Copy</button>
    </div>
  </div>
  <div v-else class="empty-state">
    {{ loadingAllHashes ? 'Loading hashes…' : 'No hashes loaded yet.' }}
  </div>
</div>
</template>

<script setup>
import AppIcon from '@/components/AppIcon.vue'
import { computed, onActivated, ref } from 'vue'
import apiClient from '@/api/client'
import { useToastStore } from '@/stores/toast'
import { useCommitteeNames } from '../composables/useCommitteeNames'
import { useCopyHash } from '../composables/useCopyHash'
import { useSchools } from '../composables/useSchools'

const toastStore = useToastStore()
const { schools, loadSchools } = useSchools()
const { committeeNames, loadCommitteeNames } = useCommitteeNames()
const { copyHash } = useCopyHash()

// ---------- Hash management state ----------
const schoolName = ref('')

// ---------- Create a school (POST /admin/schools) ----------
const emptySchool = () => ({
  school_name: '',
  school_address: '',
  city: '',
  state: '',
  zip_code: '',
  payment_status: 'unpaid',
  advisor_name: '',
  advisor_email: '',
  advisor_phone: '',
  head_delegate_name: '',
  head_delegate_email: '',
  head_delegate_phone: '',
  // Optional on the backend (`SchoolRequest.invoiceURL`), and stored as NULL when blank.
  invoiceURL: ''
})

const newSchool = ref(emptySchool())
const creatingSchool = ref(false)
const createdSchool = ref(null)

// Per-school delegate hashes, keyed by school id, plus which row is mid-request.
const delegateHashesBySchool = ref({})
const generatingForSchool = ref(null)

const createSchool = async () => {
  const required = [
    ['school_name', 'school name'],
    ['school_address', 'address'],
    ['city', 'city'],
    ['state', 'state'],
    ['zip_code', 'ZIP code'],
    ['advisor_name', 'advisor name'],
    ['advisor_email', 'advisor email'],
    ['advisor_phone', 'advisor phone'],
    ['head_delegate_name', 'head delegate name'],
    ['head_delegate_email', 'head delegate email'],
    ['head_delegate_phone', 'head delegate phone']
  ]
  const missing = required.filter(([key]) => !String(newSchool.value[key] || '').trim())
  if (missing.length) {
    toastStore.showToast(
      `Fill in the following fields: ${missing.map(([, label]) => label).join(', ')}.`,
      'error'
    )
    return
  }

  creatingSchool.value = true
  try {
    // The invoice URL is optional: trimmed so a stray space is not stored as a URL, and
    // blank becomes "" which the backend turns into NULL.
    const payload = {
      ...newSchool.value,
      invoiceURL: newSchool.value.invoiceURL.trim()
    }
    const response = await apiClient.post('/admin/schools', payload)
    createdSchool.value = response.data
    newSchool.value = emptySchool()
    // The school must show up in the progress picker and in the list above.
    await loadSchools()
    toastStore.showToast(`${response.data.name} has been created, and an advisor hash has been issued.`, 'success')
  } catch (error) {
    // 409 for a duplicate name and the 400s come through the global toast interceptor
  } finally {
    creatingSchool.value = false
  }
}
// A delegate row is a committee (chosen from the ones that exist) and a country. The
// committee's own *type* is a property of the committee, set on the Committees tab, so a
// delegate never carries one: the old "Committee type" column had no database column to
// land in and was ignored by the backend.
const emptyDelegateRow = () => ({ committee: '', country: '' })
const newDelegates = ref([emptyDelegateRow()])
const generatingHashes = ref(false)
const generatedHashes = ref([])

const allHashes = ref([])
const loadingAllHashes = ref(false)

// ---------- Hash management actions ----------
const addDelegateRow = () => {
  newDelegates.value.push(emptyDelegateRow())
}

const removeDelegateRow = (index) => {
  if (newDelegates.value.length === 1) {
    newDelegates.value[0] = emptyDelegateRow()
    return
  }
  newDelegates.value.splice(index, 1)
}

// The delegate rows entered in the card below, keyed by position ("1", "2"); each value is
// [committee, country]. The school travels separately as `school_name`, and the backend
// labels every entry "<school> - #<n>" for display. Shared by both entry points so there is
// one definition of what gets submitted.
const buildAssignments = () => {
  const finalAssignments = {}
  newDelegates.value.forEach((row, index) => {
    if (!row.committee.trim() && !row.country.trim()) return
    finalAssignments[`${index + 1}`] = [row.committee.trim(), row.country.trim()]
  })
  return finalAssignments
}

// A half-filled row would be submitted as an empty committee or country, and the backend
// answers 400 without saying which row it was. Naming the row here is the useful message.
const firstIncompleteRow = () => {
  const index = newDelegates.value.findIndex((row) => {
    const committee = row.committee.trim()
    const country = row.country.trim()
    return Boolean(committee || country) && !(committee && country)
  })
  return index === -1 ? null : index + 1
}

// POST /admin/hashes for one school name. Returns null when there is nothing to send, so
// callers can bail without treating it as an error; real failures throw.
const requestHashes = async (school) => {
  const incomplete = firstIncompleteRow()
  if (incomplete !== null) {
    toastStore.showToast(`Row ${incomplete} needs both a committee and a country.`, 'error')
    return null
  }

  const finalAssignments = buildAssignments()
  if (Object.keys(finalAssignments).length === 0) {
    toastStore.showToast('Add at least one delegate row before generating hashes.', 'error')
    return null
  }
  const response = await apiClient.post('/admin/hashes', { school_name: school, finalAssignments })
  return response.data.hashes || []
}

const generateHashes = async () => {
  const school = schoolName.value.trim()
  if (!school) {
    toastStore.showToast('Choose a school before generating hashes.', 'error')
    return
  }

  generatingHashes.value = true
  try {
    const hashes = await requestHashes(school)
    if (hashes === null) return
    generatedHashes.value = hashes
    toastStore.showToast('The delegate hashes have been generated.', 'success')
  } catch (error) {
    // Errors automatically pop up via global toast interceptor
  } finally {
    generatingHashes.value = false
  }
}

// Issued from the school list: the school name comes from the row, the delegates from the
// rows below. Results are stored per school so they appear where the button was clicked.
const generateHashesForSchool = async (school) => {
  generatingForSchool.value = school.id
  try {
    const hashes = await requestHashes(school.name)
    if (hashes === null) return
    delegateHashesBySchool.value = { ...delegateHashesBySchool.value, [school.id]: hashes }
    toastStore.showToast(
      `${hashes.length} ${hashes.length === 1 ? 'hash has' : 'hashes have'} been issued for ${school.name}.`,
      'success'
    )
  } catch (error) {
    // Errors automatically pop up via global toast interceptor
  } finally {
    generatingForSchool.value = null
  }
}

const loadAllHashes = async () => {
  loadingAllHashes.value = true
  try {
    // No schoolName filter: the endpoint returns every delegate hash when it is omitted.
    const response = await apiClient.get('/admin/hashes')
    allHashes.value = response.data.hashes || []
  } catch (error) {
    // Errors automatically pop up via global toast interceptor
  } finally {
    loadingAllHashes.value = false
  }
}

// A hash and a password are separate: reissuing a hash gives a new login code but keeps the
// old password, so a delegate who has forgotten it needs this instead. Clearing the password
// puts the account back in the unclaimed state, and the same hash registers again.
const resetPassword = async (row) => {
  if (
    !window.confirm(
      `Reset the password for ${row.name}?\n\nThey will be signed out and will need to choose ` +
        `a new password through "First-Time Register" using the same hash. The hash itself does not change.`
    )
  ) {
    return
  }

  resettingPasswordId.value = row.account_id
  try {
    const response = await apiClient.post(`/admin/accounts/${row.account_id}/reset-password`)
    toastStore.showToast(
      `Password cleared for ${response.data.name}. They can register again with hash ${response.data.hash}.`,
      'success'
    )
  } catch (error) {
    // 409 (not registered yet) and everything else are toasted by the interceptor
  } finally {
    resettingPasswordId.value = null
  }
}

// ---------- Existing Schools: per-school detail, editing, deletion ----------
const selectedSchoolId = ref(null)
const schoolDetail = ref(null)
const schoolDraft = ref(null)
const delegateDrafts = ref([])
const savingSchool = ref(false)
const savingDelegateId = ref(null)
const reissuingId = ref(null)
// Which account's password is being reset, so its row can show the progress.
const resettingPasswordId = ref(null)
const deletingDelegateId = ref(null)
const deletingSchool = ref(false)

const applySchoolDetail = (detail) => {
  schoolDetail.value = detail
  schoolDraft.value = { ...detail.school }
  delegateDrafts.value = (detail.delegates || []).map((row) => ({ ...row }))
}

const loadSchoolDetail = async () => {
  if (selectedSchoolId.value === null) {
    schoolDetail.value = null
    schoolDraft.value = null
    delegateDrafts.value = []
    return
  }
  try {
    const response = await apiClient.get(`/admin/schools/${selectedSchoolId.value}`)
    applySchoolDetail(response.data)
  } catch (error) {
    // Backend errors pop up via the global toast interceptor
  }
}

const schoolDirty = computed(() => {
  if (!schoolDetail.value || !schoolDraft.value) return false
  return Object.keys(schoolDraft.value).some(
    (key) =>
      String(schoolDraft.value[key] ?? '') !== String(schoolDetail.value.school[key] ?? '')
  )
})

const delegateDirty = (row) => {
  const original = schoolDetail.value?.delegates.find((d) => d.account_id === row.account_id)
  if (!original) return false
  return (
    row.country.trim() !== original.country || row.committee.trim() !== original.committee
  )
}

const saveSchool = async () => {
  if (!schoolDetail.value || !schoolDraft.value) return
  const changes = {}
  for (const key of Object.keys(schoolDraft.value)) {
    if (String(schoolDraft.value[key] ?? '') !== String(schoolDetail.value.school[key] ?? '')) {
      changes[key] = schoolDraft.value[key]
    }
  }

  savingSchool.value = true
  try {
    const response = await apiClient.patch(`/admin/schools/${schoolDetail.value.id}`, changes)
    // A rename rewrites the delegate labels server-side, so refresh from the response -
    // but keep whatever the admin has typed into the editable columns.
    const typed = new Map(delegateDrafts.value.map((row) => [row.account_id, row]))
    applySchoolDetail(response.data)
    delegateDrafts.value = delegateDrafts.value.map((fresh) => {
      const row = typed.get(fresh.account_id)
      return row ? { ...fresh, country: row.country, committee: row.committee } : fresh
    })
    await loadSchools()
    toastStore.showToast("The school's details have been updated.", 'success')
  } catch (error) {
    // 409 / 400 / 422 all arrive as {"message": ...} and are toasted by the interceptor
  } finally {
    savingSchool.value = false
  }
}

const saveDelegate = async (row) => {
  if (!schoolDetail.value) return false
  const original = schoolDetail.value.delegates.find((d) => d.account_id === row.account_id)
  if (!original) return false

  const changes = {}
  if (row.country.trim() !== original.country) changes.country = row.country.trim()
  if (row.committee.trim() !== original.committee) changes.committee = row.committee.trim()
  if (!Object.keys(changes).length) return true

  savingDelegateId.value = row.account_id
  try {
    const response = await apiClient.patch(
      `/admin/schools/${schoolDetail.value.id}/delegates/${row.account_id}`,
      changes
    )
    Object.assign(row, response.data)
    const index = schoolDetail.value.delegates.findIndex(
      (d) => d.account_id === row.account_id
    )
    if (index !== -1) schoolDetail.value.delegates[index] = { ...response.data }
    toastStore.showToast("The delegate's details have been updated.", 'success')
    return true
  } catch (error) {
    return false
  } finally {
    savingDelegateId.value = null
  }
}

const reissueHash = async (row) => {
  // The regenerate endpoint identifies a delegate by committee + country, so pending edits
  // have to be saved first or it would reissue the hash of the old assignment.
  if (delegateDirty(row) && !(await saveDelegate(row))) return
  if (
    !window.confirm(
      `Reissue the hash for ${row.country} (${row.committee})?\n\nThe current hash will stop working immediately.`
    )
  ) {
    return
  }

  reissuingId.value = row.account_id
  try {
    const response = await apiClient.post('/admin/hashes/regenerate/delegate', {
      committee: row.committee,
      country: row.country
    })
    row.hash = response.data.hash
    const original = schoolDetail.value.delegates.find((d) => d.account_id === row.account_id)
    if (original) original.hash = response.data.hash
    toastStore.showToast('A new hash has been issued; the old one no longer works.', 'success')
  } catch (error) {
    // toasted by the interceptor
  } finally {
    reissuingId.value = null
  }
}

const deleteDelegate = async (row) => {
  // The row is an editable draft; the saved values live in schoolDetail. Using row.country
  // would send an unsaved edit as the confirmation and get a confusing 400 back.
  const saved = schoolDetail.value?.delegates.find((d) => d.account_id === row.account_id)
  if (!saved) return

  const warns = []
  if (saved.has_paper) warns.push('and their stored paper')
  const graded = saved.paper_status === 'graded' ? '\n\nThis delegate has a graded paper.' : ''
  const warning =
    `Delete ${saved.country} (${schoolDetail.value.school.school_name}) ` +
    `from ${saved.committee}?\n\n` +
    'This removes their account, hash' +
    (warns.length ? ` ${warns.join(' ')}` : '') +
    '.' + graded + '\n\nThis cannot be undone.'
  if (!window.confirm(warning)) return

  deletingDelegateId.value = saved.account_id
  try {
    const response = await apiClient.delete(
      `/admin/committees/${encodeURIComponent(saved.committee)}/delegates/${saved.account_id}`,
      { params: { confirm: saved.country } }
    )
    schoolDetail.value.delegates = schoolDetail.value.delegates.filter(
      (d) => d.account_id !== saved.account_id
    )
    delegateDrafts.value = delegateDrafts.value.filter(
      (d) => d.account_id !== saved.account_id
    )
    const failed = response.data.files_failed || 0
    if (failed > 0) {
      toastStore.showToast(
        `${saved.country} was removed, but ${failed} paper file${failed === 1 ? '' : 's'} could not be deleted. Check PAPER_UPLOAD_DIR.`,
        'error'
      )
    } else {
      toastStore.showToast(`${saved.country} has been removed from ${saved.committee}.`, 'success')
    }
  } catch (error) {
    // toasted by the interceptor
  } finally {
    deletingDelegateId.value = null
  }
}

const deleteSchool = async () => {
  const detail = schoolDetail.value
  if (!detail) return

  const delegates = detail.delegates.length
  const papers = detail.delegates.filter((row) => row.has_paper).length
  const warning =
    `Delete "${detail.school.school_name}"?\n\n` +
    `This removes ${delegates} delegate${delegates === 1 ? '' : 's'} and their hashes` +
    (papers ? `, plus ${papers} stored paper${papers === 1 ? '' : 's'}` : '') +
    '.\n\nThis cannot be undone.'
  if (!window.confirm(warning)) return

  deletingSchool.value = true
  try {
    const response = await apiClient.delete(`/admin/schools/${detail.id}`, {
      // The server checks this, so a stray request cannot delete a school by id alone.
      params: { confirm: detail.school.school_name }
    })
    toastStore.showToast(
      `${response.data.school} has been deleted, along with ${response.data.delegates_deleted} delegate${response.data.delegates_deleted === 1 ? '' : 's'}.`,
      'success'
    )
    selectedSchoolId.value = null
    schoolDetail.value = null
    schoolDraft.value = null
    delegateDrafts.value = []
    await loadSchools()
  } catch (error) {
    // toasted by the interceptor
  } finally {
    deletingSchool.value = false
  }
}

// Entry refresh, matching what the old switchTab did: fetch the list only if it is cold,
// and keep the committee dropdown current so it never offers a deleted committee.
onActivated(() => {
  if (!schools.value.length) loadSchools()
  if (!committeeNames.value.length) loadCommitteeNames()
})

</script>
