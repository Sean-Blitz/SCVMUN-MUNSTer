<template>
  <div class="section-card program-section-card">
    <div class="card-header-action">
      <h2>Committee Map</h2>
    </div>
    <p class="section-desc">
      The public page shows a committee dropdown at the top right of the map section.
      Each committee in this list becomes one option, and its uploaded image is what the
      map displays when that committee is selected. An optional GPS ping link adds an
      “Open in GPS” button beneath that image.
    </p>

    <div class="program-two-col">
      <div class="field-pair">
        <label class="field-label">Map section heading</label>
        <input
          v-model="committeeMap.title"
          class="text-input"
          type="text"
          aria-label="Committee map section heading"
        />
      </div>
      <div class="field-pair">
        <label class="field-label">Placeholder text (when an image is missing)</label>
        <textarea
          v-model="committeeMap.placeholder"
          class="text-input"
          rows="3"
          aria-label="Committee map placeholder text"
        ></textarea>
      </div>
    </div>

    <div class="program-committees">
      <div class="program-items-head">
        <h3>Committees ({{ committeeMap.committees.length }}/{{ maxCommittees }})</h3>
        <button
          class="btn-secondary"
          type="button"
          :disabled="committeeMap.committees.length >= maxCommittees"
          @click="addCommittee"
        >
          + Add committee
        </button>
      </div>

      <p v-if="!committeeMap.committees.length" class="program-list-empty">
        No committees yet. Add one so it appears in the dropdown on the page.
      </p>

      <div
        v-for="(committee, index) in committeeMap.committees"
        :key="index"
        class="program-committee-row"
      >
        <div class="program-committee-head">
          <div class="field-pair">
            <label class="field-label">Committee name</label>
            <input
              v-model="committee.name"
              class="text-input"
              type="text"
              placeholder="e.g. DISEC"
              aria-label="Committee name"
            />
          </div>
          <button
            class="btn-copy btn-copy-danger"
            type="button"
            @click="removeCommittee(index)"
          >
            Remove committee
          </button>
        </div>

        <div class="field-pair">
          <label class="field-label">GPS ping URL (optional)</label>
          <input
            v-model="committee.pingUrl"
            class="text-input"
            type="url"
            placeholder="https://maps.app.goo.gl/..."
            aria-label="Committee GPS ping URL"
          />
          <p class="program-field-hint">
            Paste a Google Maps pin/share link. It opens in the browser or the Maps app.
          </p>
        </div>

        <ProgramImageField
          v-model:image="committee.image"
          :label="`${committee.name || `Committee ${index + 1}`} room map`"
          :suggestion="mapSuggestion"
          :persisted="isPersisted(committee.image)"
        />
      </div>
    </div>
  </div>
</template>

<script setup>
import { computed } from 'vue'
import ProgramImageField from './ProgramImageField.vue'

const props = defineProps({
  committeeMap: { type: Object, required: true },
  savedImageIds: { type: Array, default: () => [] },
  maxCommittees: { type: Number, default: 100 },
  mapSuggestion: {
    type: String,
    default:
      'Suggested: 1600 × 1000 px, JPG/PNG/WebP, up to 5 MB. Clear room maps are easier to read on mobile.'
  }
})

const persistedIds = computed(() => new Set(props.savedImageIds || []))
const isPersisted = (image) => Boolean(image?.id && persistedIds.value.has(image.id))

const addCommittee = () => {
  if (props.committeeMap.committees.length >= props.maxCommittees) return
  props.committeeMap.committees.push({ name: '', image: null, pingUrl: '' })
}

const removeCommittee = (index) => {
  const committee = props.committeeMap.committees[index]
  const name = committee?.name || `Committee ${index + 1}`
  if (!window.confirm(`Remove ${name} from the committee map list?`)) return
  props.committeeMap.committees.splice(index, 1)
}
</script>

<style scoped>
.program-two-col {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 12px;
}

.program-committees {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.program-items-head {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
}

.program-items-head h3 {
  margin: 0;
}

.program-committee-row {
  display: flex;
  flex-direction: column;
  gap: 12px;
  padding: 12px;
  border: 1px solid #e8f0f7;
  border-radius: 6px;
  background-color: #fbfdff;
}

.program-committee-head {
  display: flex;
  align-items: flex-end;
  gap: 10px;
  flex-wrap: wrap;
}

.program-committee-head .field-pair {
  flex: 1;
}

.program-list-empty {
  margin: 0;
  padding: 12px;
  border: 1px dashed #cfe0ee;
  border-radius: 6px;
  color: #5b6b7d;
  font-size: 0.92rem;
  text-align: center;
}

.program-field-hint {
  margin: 2px 0 0;
  font-size: 0.85rem;
  line-height: 1.45;
  color: #5b6b7d;
}

@media (max-width: 720px) {
  .program-two-col {
    grid-template-columns: minmax(0, 1fr);
  }
}
</style>
