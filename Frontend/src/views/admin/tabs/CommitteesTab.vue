<template>
<!-- CREATE -->
<div class="section-card">
  <h2>Create a Committee</h2>
  <p class="section-desc">
    Delegates can only be registered into a committee that already exists. If Schools Management
    reported a missing committee, create it here first.
  </p>
  <div class="school-fields">
    <div class="field-pair">
      <label class="field-label" for="new-committee-name">Name</label>
      <input id="new-committee-name" v-model="newCommittee.committee_name" class="text-input" type="text" placeholder="e.g. DISEC" />
    </div>
    <div class="field-pair">
      <label class="field-label" for="new-committee-type">Type (optional)</label>
      <input id="new-committee-type" v-model="newCommittee.committee_type" class="text-input" type="text" placeholder="e.g. General Assembly" />
    </div>
    <div class="field-pair">
      <label class="field-label" for="new-committee-topic">Topic (optional)</label>
      <input id="new-committee-topic" v-model="newCommittee.topic" class="text-input" type="text" placeholder="e.g. Nuclear disarmament" />
    </div>
    <div class="field-pair field-pair-wide">
      <span class="field-label">Delegation</span>
      <label class="checkbox-label" for="new-committee-double">
        <input id="new-committee-double" v-model="newCommittee.double_delegation" type="checkbox" />
        <span>Double delegation — each sign-in represents two delegates</span>
      </label>
    </div>
  </div>
  <div class="row-actions">
    <button class="btn-refresh" :disabled="creatingCommittee" @click="createCommittee">
      {{ creatingCommittee ? 'Creating...' : 'Create Committee' }}
    </button>
  </div>
</div>

<!-- PICKER -->
<div class="section-card">
  <h2>Existing Committees</h2>
  <select id="committee-picker" v-model="selectedCommittee" class="text-input" @change="loadCommitteeDetail">
    <option value="">Choose a committee…</option>
    <option v-for="name in committeeNames" :key="name" :value="name">{{ name }}</option>
  </select>
  <div v-if="!committeeNames.length" class="empty-state">
    No committees have been created yet.
  </div>
</div>

<!-- DETAILS -->
<div v-if="committeeDetail" class="section-card">
  <div class="card-header-action">
    <h2>Committee: {{ committeeDetail.committee_name }}</h2>
    <button class="btn-refresh" :disabled="!committeeDirty || savingCommittee" @click="saveCommittee">
      {{ savingCommittee ? 'Saving...' : 'Save changes' }}
    </button>
  </div>
  <p class="section-desc">
    Renaming the committee also updates every delegate, chair and committee announcement that
    refers to it.
  </p>
  <div class="school-fields">
    <div class="field-pair">
      <label class="field-label" for="edit-committee-name">Name</label>
      <input id="edit-committee-name" v-model="committeeDraft.committee_name" class="text-input" type="text" />
    </div>
    <div class="field-pair">
      <label class="field-label" for="edit-committee-type">Type</label>
      <input id="edit-committee-type" v-model="committeeDraft.committee_type" class="text-input" type="text" />
    </div>
    <div class="field-pair">
      <label class="field-label" for="edit-committee-topic">Topic</label>
      <input id="edit-committee-topic" v-model="committeeDraft.topic" class="text-input" type="text" />
    </div>
    <div class="field-pair field-pair-wide">
      <span class="field-label">Delegation</span>
      <label class="checkbox-label" for="edit-committee-double">
        <input id="edit-committee-double" v-model="committeeDraft.double_delegation" type="checkbox" />
        <span>
          Double delegation — each sign-in represents two delegates. The delegate counts on
          Diagnostics, the chair dashboard and advisor rosters double when this is ticked.
        </span>
      </label>
    </div>
  </div>
</div>

<!-- CHAIRS -->
<div v-if="committeeDetail" class="section-card">
  <h2>Chairs ({{ committeeDetail.chairs.length }})</h2>
  <p class="section-desc">
    Chairs register themselves with their hash through "First-Time Register". If you reissue a
    hash, the old one stops working right away.
  </p>

  <div v-if="!committeeDetail.chairs.length" class="empty-state">
    No chairs have been added to this committee yet.
  </div>
  <div v-else class="chair-table">
    <div class="chair-head">
      <span>Name</span><span>Email</span><span>Hash</span><span></span>
    </div>
    <div v-for="row in chairDrafts" :key="row.account_id" class="chair-row">
      <input v-model="row.name" class="text-input" type="text" />
      <input v-model="row.email" class="text-input" type="text" />
      <span class="hash-value">{{ row.hash }}</span>
      <div class="delegate-actions">
        <button class="btn-refresh" :disabled="!chairDirty(row) || savingChairId === row.account_id" @click="saveChair(row)">
          {{ savingChairId === row.account_id ? 'Saving...' : 'Save' }}
        </button>
        <button class="btn-copy" @click="copyHash(row.hash)">Copy</button>
        <button class="btn-copy" :disabled="reissuingChairId === row.account_id" @click="reissueChair(row)">
          {{ reissuingChairId === row.account_id ? 'Reissuing...' : 'Reissue' }}
        </button>
        <button
          class="btn-copy"
          :disabled="resettingPasswordId === row.account_id"
          title="Clear their password so they can register again with this hash"
          @click="resetPassword(row, row.name)"
        >
          {{ resettingPasswordId === row.account_id ? 'Resetting...' : 'Reset password' }}
        </button>
        <button class="btn-copy btn-copy-danger" :disabled="removingChairId === row.account_id" @click="removeChair(row)">
          {{ removingChairId === row.account_id ? 'Removing...' : 'Remove' }}
        </button>
      </div>
    </div>
  </div>

  <div class="school-fields chair-add">
    <div class="field-pair">
      <label class="field-label" for="new-chair-name">New chair name</label>
      <input id="new-chair-name" v-model="newChair.name" class="text-input" type="text" placeholder="Jane Doe" />
    </div>
    <div class="field-pair">
      <label class="field-label" for="new-chair-email">New chair email</label>
      <input id="new-chair-email" v-model="newChair.email" class="text-input" type="text" placeholder="jane@lhs.edu" />
    </div>
  </div>
  <div class="row-actions">
    <button class="btn-refresh" :disabled="addingChair" @click="addChair">
      {{ addingChair ? 'Adding...' : 'Add chair & issue hash' }}
    </button>
  </div>
</div>

<!-- DELEGATES -->
<div v-if="committeeDetail" class="section-card">
  <h2>Delegates ({{ committeeDetail.delegates.length }})</h2>
  <p class="section-desc">
    To change a delegate's country or committee, use Existing Schools. This table only reissues
    hashes and removes delegates from the committee.
  </p>

  <div v-if="!committeeDetail.delegates.length" class="empty-state">
    No delegates have been registered in this committee yet.
  </div>
  <div v-else class="delegate-table">
    <div class="delegate-head">
      <span>School</span><span>Country</span><span>Paper</span><span>Hash</span><span></span>
    </div>
    <div v-for="row in committeeDetail.delegates" :key="row.account_id" class="delegate-row committee-row">
      <span class="delegate-label">{{ row.school_name }}</span>
      <span>{{ row.country }}</span>
      <span class="paper-badge" :class="'is-' + row.paper_status">
        {{ row.paper_status }}<template v-if="row.paper_grade"> · {{ row.paper_grade }}</template><template
          v-if="!row.has_paper && row.paper_status !== 'unsubmitted'"
        > (no file)</template>
      </span>
      <span class="hash-value">{{ row.hash }}</span>
      <div class="delegate-actions">
        <button class="btn-copy" @click="copyHash(row.hash)">Copy</button>
        <button class="btn-copy" :disabled="reissuingDelegateId === row.account_id" @click="reissueCommitteeDelegate(row)">
          {{ reissuingDelegateId === row.account_id ? 'Reissuing...' : 'Reissue' }}
        </button>
        <button
          class="btn-copy"
          :disabled="resettingPasswordId === row.account_id"
          title="Clear their password so they can register again with this hash"
          @click="resetPassword(row, `${row.country} (${row.school_name})`)"
        >
          {{ resettingPasswordId === row.account_id ? 'Resetting...' : 'Reset password' }}
        </button>
        <button class="btn-copy btn-copy-danger" :disabled="removingDelegateId === row.account_id" @click="removeCommitteeDelegate(row)">
          {{ removingDelegateId === row.account_id ? 'Removing...' : 'Remove' }}
        </button>
      </div>
    </div>
  </div>
</div>
</template>

<script setup>
import { computed, onActivated, ref } from 'vue'
import apiClient from '@/api/client'
import { useToastStore } from '@/stores/toast'
import { useCommitteeNames } from '../composables/useCommitteeNames'
import { useCopyHash } from '../composables/useCopyHash'

const toastStore = useToastStore()
const { committeeNames, loadCommitteeNames } = useCommitteeNames()
const { copyHash } = useCopyHash()

// ---------- Committees: create, rename, chairs, delegate removal ----------
// Also feeds the <datalist> every committee input in the page uses, because a delegate can
// only be minted into a committee that exists.
const selectedCommittee = ref('')
const committeeDetail = ref(null)
const committeeDraft = ref(null)
const chairDrafts = ref([])
const newCommittee = ref({ committee_name: '', committee_type: '', topic: '', double_delegation: false })
const creatingCommittee = ref(false)
const savingCommittee = ref(false)
const newChair = ref({ name: '', email: '' })
const addingChair = ref(false)
const savingChairId = ref(null)
const reissuingChairId = ref(null)
// One action at a time; both lists key their rows by account id.
const resettingPasswordId = ref(null)
const removingChairId = ref(null)
const reissuingDelegateId = ref(null)
const removingDelegateId = ref(null)

const applyCommitteeDetail = (detail) => {
  committeeDetail.value = detail
  committeeDraft.value = {
    committee_name: detail.committee_name,
    committee_type: detail.committee_type || '',
    topic: detail.topic || '',
    double_delegation: Boolean(detail.double_delegation)
  }
  chairDrafts.value = (detail.chairs || []).map((chair) => ({ ...chair }))
}

const loadCommitteeDetail = async () => {
  if (!selectedCommittee.value) {
    committeeDetail.value = null
    committeeDraft.value = null
    chairDrafts.value = []
    return
  }
  try {
    const response = await apiClient.get(
      `/admin/committees/${encodeURIComponent(selectedCommittee.value)}`
    )
    applyCommitteeDetail(response.data)
  } catch (error) {
    // toasted by the interceptor
  }
}

const createCommittee = async () => {
  const name = newCommittee.value.committee_name.trim()
  if (!name) {
    toastStore.showToast('Enter a committee name.', 'error')
    return
  }

  creatingCommittee.value = true
  try {
    const response = await apiClient.post('/admin/committees', {
      committee_name: name,
      committee_type: newCommittee.value.committee_type.trim() || null,
      topic: newCommittee.value.topic.trim() || null,
      double_delegation: newCommittee.value.double_delegation
    })
    newCommittee.value = {
      committee_name: '',
      committee_type: '',
      topic: '',
      double_delegation: false
    }
    await loadCommitteeNames()
    selectedCommittee.value = response.data.committee_name
    applyCommitteeDetail(response.data)
    toastStore.showToast('The committee has been created.', 'success')
  } catch (error) {
    // 409 / 400 / 422 arrive with a message and are toasted by the interceptor
  } finally {
    creatingCommittee.value = false
  }
}

const committeeDirty = computed(() => {
  if (!committeeDetail.value || !committeeDraft.value) return false
  return (
    committeeDraft.value.committee_name.trim() !== committeeDetail.value.committee_name ||
    (committeeDraft.value.committee_type || '') !== (committeeDetail.value.committee_type || '') ||
    (committeeDraft.value.topic || '') !== (committeeDetail.value.topic || '') ||
    Boolean(committeeDraft.value.double_delegation) !== Boolean(committeeDetail.value.double_delegation)
  )
})

const saveCommittee = async () => {
  if (!committeeDetail.value || !committeeDraft.value) return
  const changes = {}
  if (committeeDraft.value.committee_name.trim() !== committeeDetail.value.committee_name) {
    changes.committee_name = committeeDraft.value.committee_name.trim()
  }
  if ((committeeDraft.value.committee_type || '') !== (committeeDetail.value.committee_type || '')) {
    changes.committee_type = committeeDraft.value.committee_type.trim() || null
  }
  if ((committeeDraft.value.topic || '') !== (committeeDetail.value.topic || '')) {
    changes.topic = committeeDraft.value.topic.trim() || null
  }
  if (Boolean(committeeDraft.value.double_delegation) !== Boolean(committeeDetail.value.double_delegation)) {
    changes.double_delegation = Boolean(committeeDraft.value.double_delegation)
  }

  savingCommittee.value = true
  try {
    const response = await apiClient.patch(
      `/admin/committees/${encodeURIComponent(committeeDetail.value.committee_name)}`,
      changes
    )
    // Keep unsaved chair edits; a rename does not touch them.
    const typed = new Map(chairDrafts.value.map((chair) => [chair.account_id, chair]))
    applyCommitteeDetail(response.data)
    chairDrafts.value = chairDrafts.value.map((fresh) => {
      const row = typed.get(fresh.account_id)
      return row ? { ...fresh, name: row.name, email: row.email } : fresh
    })
    selectedCommittee.value = response.data.committee_name
    await loadCommitteeNames()
    toastStore.showToast("The committee's details have been updated.", 'success')
  } catch (error) {
    // toasted by the interceptor
  } finally {
    savingCommittee.value = false
  }
}

const chairDirty = (row) => {
  const original = committeeDetail.value?.chairs.find((c) => c.account_id === row.account_id)
  if (!original) return false
  return row.name.trim() !== original.name || row.email.trim() !== original.email
}

const saveChair = async (row) => {
  if (!committeeDetail.value) return false
  const original = committeeDetail.value.chairs.find((c) => c.account_id === row.account_id)
  if (!original) return false
  const changes = {}
  if (row.name.trim() !== original.name) changes.name = row.name.trim()
  if (row.email.trim() !== original.email) changes.email = row.email.trim()
  if (!Object.keys(changes).length) return true

  savingChairId.value = row.account_id
  try {
    const response = await apiClient.patch(
      `/admin/committees/${encodeURIComponent(committeeDetail.value.committee_name)}/chairs/${row.account_id}`,
      changes
    )
    Object.assign(row, response.data)
    const index = committeeDetail.value.chairs.findIndex((c) => c.account_id === row.account_id)
    if (index !== -1) committeeDetail.value.chairs[index] = { ...response.data }
    toastStore.showToast("The chair's details have been updated.", 'success')
    return true
  } catch (error) {
    return false
  } finally {
    savingChairId.value = null
  }
}

const addChair = async () => {
  if (!committeeDetail.value) return
  const name = newChair.value.name.trim()
  const email = newChair.value.email.trim()
  if (!name || !email) {
    toastStore.showToast('Enter the chair name and email.', 'error')
    return
  }

  addingChair.value = true
  try {
    const response = await apiClient.post(
      `/admin/committees/${encodeURIComponent(committeeDetail.value.committee_name)}/chairs`,
      { name, email }
    )
    committeeDetail.value.chairs = [...committeeDetail.value.chairs, response.data]
    chairDrafts.value = [...chairDrafts.value, { ...response.data }]
    newChair.value = { name: '', email: '' }
    toastStore.showToast('Chair added. Give them the hash so they can register.', 'success')
  } catch (error) {
    // toasted by the interceptor
  } finally {
    addingChair.value = false
  }
}

const reissueChair = async (row) => {
  if (chairDirty(row) && !(await saveChair(row))) return
  if (!window.confirm(`Reissue ${row.name}'s hash?\n\nThe current hash will stop working immediately.`)) {
    return
  }

  reissuingChairId.value = row.account_id
  try {
    const response = await apiClient.post('/admin/hashes/regenerate/chair', {
      account_id: row.account_id
    })
    row.hash = response.data.hash
    const index = committeeDetail.value.chairs.findIndex((c) => c.account_id === row.account_id)
    if (index !== -1) committeeDetail.value.chairs[index].hash = response.data.hash
    toastStore.showToast('A new hash has been issued; the old one no longer works.', 'success')
  } catch (error) {
    // toasted by the interceptor
  } finally {
    reissuingChairId.value = null
  }
}

// Reissuing a hash changes the login code but keeps the old password, which is no help to
// someone who has forgotten it. This clears the password instead: the account returns to the
// unclaimed state and the same hash registers again through "First-Time Register".
const resetPassword = async (row, label) => {
  if (
    !window.confirm(
      `Reset the password for ${label}?\n\nThey will be signed out, and must use ` +
        `"First-Time Register" with their hash to choose a new one. The hash does not change.`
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

const removeChair = async (row) => {
  if (
    !window.confirm(
      `Remove ${row.name} as a chair of ${committeeDetail.value.committee_name}?\n\nTheir account and hash are deleted.`
    )
  ) {
    return
  }

  removingChairId.value = row.account_id
  try {
    await apiClient.delete(
      `/admin/committees/${encodeURIComponent(committeeDetail.value.committee_name)}/chairs/${row.account_id}`
    )
    committeeDetail.value.chairs = committeeDetail.value.chairs.filter(
      (c) => c.account_id !== row.account_id
    )
    chairDrafts.value = chairDrafts.value.filter((c) => c.account_id !== row.account_id)
    toastStore.showToast('The chair has been removed, along with their account and hash.', 'success')
  } catch (error) {
    // toasted by the interceptor
  } finally {
    removingChairId.value = null
  }
}

const reissueCommitteeDelegate = async (row) => {
  if (
    !window.confirm(
      `Reissue the hash for ${row.country} (${row.school_name})?\n\nThe current hash will stop working immediately.`
    )
  ) {
    return
  }

  reissuingDelegateId.value = row.account_id
  try {
    const response = await apiClient.post('/admin/hashes/regenerate/delegate', {
      committee: committeeDetail.value.committee_name,
      country: row.country
    })
    row.hash = response.data.hash
    toastStore.showToast('A new hash has been issued; the old one no longer works.', 'success')
  } catch (error) {
    // toasted by the interceptor
  } finally {
    reissuingDelegateId.value = null
  }
}

const removeCommitteeDelegate = async (row) => {
  const graded = row.paper_status === 'graded' ? '\n\nThis delegate has a graded paper.' : ''
  if (
    !window.confirm(
      `Remove ${row.country} (${row.school_name}) from ${committeeDetail.value.committee_name}?` +
        '\n\nTheir account, hash and stored paper are deleted.' +
        graded
    )
  ) {
    return
  }

  removingDelegateId.value = row.account_id
  try {
    const response = await apiClient.delete(
      `/admin/committees/${encodeURIComponent(committeeDetail.value.committee_name)}/delegates/${row.account_id}`,
      // The server checks intent itself, so a stray request cannot delete by id alone.
      { params: { confirm: row.country } }
    )
    committeeDetail.value.delegates = committeeDetail.value.delegates.filter(
      (d) => d.account_id !== row.account_id
    )
    toastStore.showToast(`${response.data.delegate} has been removed from the committee.`, 'success')
  } catch (error) {
    // toasted by the interceptor
  } finally {
    removingDelegateId.value = null
  }
}

// Cold-load the dropdown on entry; creating a committee refreshes it explicitly.
onActivated(() => {
  if (!committeeNames.value.length) loadCommitteeNames()
})

</script>
