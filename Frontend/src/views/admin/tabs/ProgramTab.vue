<template>
  <div class="section-card program-admin-head">
    <div class="card-header-action">
      <h2>Event Program</h2>
      <div class="program-admin-actions">
        <button
          class="program-toggle"
          type="button"
          role="switch"
          :aria-checked="released"
          :disabled="!loaded || loading || togglingRelease"
          @click="toggleRelease"
        >
          <span class="program-toggle-track" aria-hidden="true">
            <span class="program-toggle-thumb"></span>
          </span>
          <span class="program-toggle-label">Display program</span>
        </button>
        <button
          class="btn-secondary"
          type="button"
          :disabled="loading || saving"
          @click="refresh"
        >
          Refresh
        </button>
        <button
          class="btn-refresh"
          type="button"
          :disabled="!program || !dirty || loading || saving"
          @click="saveProgram"
        >
          {{ saving ? 'Saving…' : 'Save program' }}
        </button>
      </div>
    </div>
    <p class="section-desc">
      This tab edits everything on the public Event Program page: the conference title,
      every section heading and paragraph, every adjustable list and every image. Text is
      stored in Postgres; uploaded images are stored under the server's data directory.
    </p>
    <p v-if="loaded" class="program-release-status" :class="{ 'is-off': !released }">
      {{
        released
          ? 'The Event Program page is visible to the public.'
          : 'The public Event Program page currently shows “Program not released yet”.'
      }}
    </p>

    <div v-if="loading && !program" class="empty-state">
      Loading the Event Program…
    </div>
    <div v-else-if="!program" class="empty-state">
      The Event Program could not be loaded. Use Refresh to try again.
    </div>
    <template v-else>
      <div class="field-pair">
        <label class="field-label">Program title (conference name)</label>
        <input
          v-model="program.conferenceName"
          class="text-input"
          type="text"
          aria-label="Program title"
        />
      </div>
      <p v-if="dirty" class="capacity-warning">Unsaved changes</p>
    </template>
  </div>

  <template v-if="program">
    <ProgramTextSectionEditor
      heading="Letter from the Secretary General"
      :section="program.letter"
      :saved-image-ids="savedImageIds"
    />

    <ProgramTextSectionEditor
      heading="Special Thanks"
      :section="program.specialThanks"
      supports-members
      members-heading="Special Thanks list"
      members-add-label="Add entry"
      :saved-image-ids="savedImageIds"
    />

    <ProgramTextSectionEditor
      heading="Directors"
      :section="program.directors"
      supports-members
      members-heading="Directors list"
      members-add-label="Add director"
      :saved-image-ids="savedImageIds"
    />

    <ProgramScheduleEditor
      v-model:days="program.schedule"
      :saved-image-ids="savedImageIds"
    />

    <ProgramCommitteeEditor
      :committee-map="program.committeeMap"
      :saved-image-ids="savedImageIds"
    />

    <ProgramTextSectionEditor
      heading="About our Guest Speaker"
      :section="program.guestSpeaker"
      :saved-image-ids="savedImageIds"
    />

    <ProgramTextSectionEditor
      heading="Fundraiser"
      :section="program.fundraiser"
      :saved-image-ids="savedImageIds"
    />

    <ProgramTextSectionEditor
      heading="Important Notes"
      :section="program.importantNotes"
      :saved-image-ids="savedImageIds"
    />

    <div class="section-card program-section-card">
      <div class="card-header-action">
        <h2>Nearby Restaurants</h2>
      </div>
      <p class="section-desc">
        The full-width static map at the bottom of the page. Upload a map image here, or
        leave it empty to show the placeholder text.
      </p>

      <div class="field-pair">
        <label class="field-label">Section heading</label>
        <input
          v-model="program.restaurants.title"
          class="text-input"
          type="text"
          aria-label="Restaurant map section heading"
        />
      </div>

      <ProgramImageField
        v-model:image="program.restaurants.image"
        label="Restaurant map image"
        suggestion="Suggested: 1600 × 900 px, JPG/PNG/WebP, up to 5 MB. Use a static map image from your preferred map provider."
        :persisted="isPersisted(program.restaurants.image)"
      />

      <div class="field-pair">
        <label class="field-label">Placeholder text (when the image is missing)</label>
        <textarea
          v-model="program.restaurants.placeholder"
          class="text-input"
          rows="2"
          aria-label="Restaurant map placeholder text"
        ></textarea>
      </div>

      <div class="field-pair">
        <label class="field-label">Caption</label>
        <textarea
          v-model="program.restaurants.caption"
          class="text-input"
          rows="2"
          aria-label="Restaurant map caption"
        ></textarea>
      </div>
    </div>

    <div class="row-actions">
      <button
        class="btn-refresh"
        type="button"
        :disabled="!dirty || loading || saving"
        @click="saveProgram"
      >
        {{ saving ? 'Saving…' : 'Save program' }}
      </button>
    </div>
  </template>
</template>

<script setup>
import { computed, onActivated, ref } from 'vue'
import apiClient from '@/api/client'
import { useToastStore } from '@/stores/toast'
import ProgramCommitteeEditor from './program/ProgramCommitteeEditor.vue'
import ProgramImageField from './program/ProgramImageField.vue'
import ProgramScheduleEditor from './program/ProgramScheduleEditor.vue'
import ProgramTextSectionEditor from './program/ProgramTextSectionEditor.vue'

const toastStore = useToastStore()

const program = ref(null)
const loading = ref(false)
const saving = ref(false)
const togglingRelease = ref(false)
const loaded = ref(false)
const savedSignature = ref('')
const savedImageIds = ref([])
const released = ref(true)

const dirty = computed(
  () =>
    program.value !== null &&
    JSON.stringify(program.value) !== savedSignature.value
)

const collectImageIds = (node, found = new Set()) => {
  if (Array.isArray(node)) {
    node.forEach((child) => collectImageIds(child, found))
    return found
  }
  if (node && typeof node === 'object') {
    if (typeof node.id === 'number' && typeof node.url === 'string') {
      found.add(node.id)
    }
    Object.values(node).forEach((child) => collectImageIds(child, found))
  }
  return found
}

const applyProgram = (data) => {
  const { released: isReleased = true, ...content } = data
  program.value = content
  released.value = isReleased
  savedSignature.value = JSON.stringify(content)
  savedImageIds.value = [...collectImageIds(content)]
  loaded.value = true
}

const loadProgram = async ({ force = false } = {}) => {
  if (loading.value) return
  // Switching tabs should not throw away a half-filled editor. Refresh is the explicit
  // way to discard it.
  if (!force && loaded.value && dirty.value) return

  loading.value = true
  try {
    const response = await apiClient.get('/admin/program')
    applyProgram(response.data)
  } catch {
    // The global interceptor shows the backend's message.
  } finally {
    loading.value = false
  }
}

const refresh = () => {
  if (dirty.value && !window.confirm('Discard unsaved changes and reload the program?')) {
    return
  }
  loadProgram({ force: true })
}

const saveProgram = async () => {
  if (!program.value || saving.value) return
  saving.value = true
  try {
    const response = await apiClient.put('/admin/program', program.value)
    applyProgram(response.data)
    toastStore.showToast('Event Program saved.', 'success')
  } catch {
    // The global interceptor shows the backend's message; keep the draft for a retry.
  } finally {
    saving.value = false
  }
}

const toggleRelease = async () => {
  if (!loaded.value || togglingRelease.value) return
  const next = !released.value
  togglingRelease.value = true
  try {
    const response = await apiClient.patch('/admin/program/release', { released: next })
    released.value = Boolean(response.data.released)
    toastStore.showToast(
      released.value
        ? 'The Event Program is now displayed.'
        : 'The Event Program is now hidden.',
      'success'
    )
  } catch {
    // The global interceptor shows the backend's message; keep the old switch state.
  } finally {
    togglingRelease.value = false
  }
}

const persistedImageIds = computed(() => new Set(savedImageIds.value))
const isPersisted = (image) => Boolean(image?.id && persistedImageIds.value.has(image.id))

onActivated(() => {
  // Keep unsaved edits when the admin switches away and back; otherwise re-read.
  if (!loaded.value || !dirty.value) loadProgram()
})
</script>

<style scoped>
.program-admin-head .card-header-action {
  flex-wrap: wrap;
  gap: 10px;
}

.program-admin-actions {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 10px;
}

.program-toggle {
  display: inline-flex;
  align-items: center;
  gap: 10px;
  padding: 0;
  border: none;
  background: transparent;
  color: #00007e;
  font-family: inherit;
  font-size: 0.98rem;
  line-height: 1.4;
  cursor: pointer;
}

.program-toggle:disabled {
  opacity: 0.55;
  cursor: not-allowed;
}

.program-toggle:focus-visible {
  outline: 2px solid #009ddb;
  outline-offset: 4px;
  border-radius: 999px;
}

.program-toggle-track {
  position: relative;
  flex: none;
  width: 44px;
  height: 24px;
  border: 1px solid #cbd5e1;
  border-radius: 999px;
  background-color: #cbd5e1;
  transition: background-color 0.2s ease, border-color 0.2s ease;
}

.program-toggle[aria-checked='true'] .program-toggle-track {
  border-color: #16a34a;
  background-color: #16a34a;
}

.program-toggle-thumb {
  position: absolute;
  top: 2px;
  left: 2px;
  width: 18px;
  height: 18px;
  border-radius: 50%;
  background-color: #ffffff;
  box-shadow: 0 1px 2px rgba(0, 0, 0, 0.25);
  transition: transform 0.2s ease;
}

.program-toggle[aria-checked='true'] .program-toggle-thumb {
  transform: translateX(20px);
}

.program-release-status {
  margin: 0;
  font-size: 0.95rem;
  line-height: 1.5;
  color: #166534;
}

.program-release-status.is-off {
  color: #92400e;
}
</style>
